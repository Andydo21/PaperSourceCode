from unittest import TestCase
from unittest.mock import Mock


def entailment_proof(claim,polarity='affirmed',supported=True):
    from extraction.services.gliner_identity_classifier import NLI_SCHEMA,NLI_MODEL_ID,NLI_REVISION,source_claim_digest
    row=dict(contradiction=.01,entailment=.98 if supported else .01,neutral=.01 if supported else .98)
    return dict(id=claim['id'],schema=NLI_SCHEMA,model=NLI_MODEL_ID,revision=NLI_REVISION,
                claim_digest=source_claim_digest(claim),**{k:[dict(row),dict(row)] if k==polarity else [] for k in ('affirmed','negated')})


def kind_proof(claim,direct=True):
    from extraction.services.gliner_identity_classifier import RELATION_KIND_LABELS,source_claim_digest
    winner='direct_relation' if direct else 'information_about'
    row={k:.97 if k==winner else .01 for k in RELATION_KIND_LABELS}
    return dict(relation_kind_digest=source_claim_digest(claim),relation_kind_scores=[dict(row),dict(row)])


class GLiNERIdentityClassifierTests(TestCase):
    def test_relation_claim_review_uses_model_scores_in_both_presentations(self):
        from extraction.services.gliner_identity_classifier import infer_relation_claims,RELATION_SUPPORT_LABELS
        predictor=Mock()
        def raw(winner):
            return dict(relation_support=[dict(label=k,confidence=.97 if k==winner else .01) for k in RELATION_SUPPORT_LABELS])
        claim=dict(id='r',head='Motor A',tail='Robot B',predicate='part of',source='Motor A is not part of Robot B.')
        role=dict(source_relation_kind=[dict(label=k,confidence=v) for k,v in kind_proof(claim)['relation_kind_scores'][0].items()])
        predictor.classify_text.side_effect=[raw('negated'),raw('negated'),role,role]
        scorer=lambda claims:[entailment_proof(c,'negated') for c in claims]
        result=infer_relation_claims([claim],predictor,scorer)
        self.assertEqual(result['decisions'][0]['status'],'negated')
        self.assertEqual(predictor.classify_text.call_count,4)
        predictor.classify_text.side_effect=[raw('affirmed'),raw('negated'),role,role]
        self.assertEqual(infer_relation_claims([claim],predictor,scorer)['decisions'][0]['status'],'unresolved')

    def test_neutral_source_entailment_blocks_even_confident_classifier(self):
        from extraction.services.gliner_identity_classifier import infer_relation_claims,RELATION_SUPPORT_LABELS
        predictor=Mock()
        claim=dict(id='r',head='A',tail='B',predicate='designed by',source='A B')
        support=dict(relation_support=[dict(label=k,confidence=.999 if k=='affirmed' else .0001) for k in RELATION_SUPPORT_LABELS])
        role=dict(source_relation_kind=[dict(label=k,confidence=v) for k,v in kind_proof(claim)['relation_kind_scores'][0].items()])
        predictor.classify_text.side_effect=[support,support,role,role]
        result=infer_relation_claims([claim],predictor,lambda claims:[entailment_proof(c,supported=False) for c in claims])
        self.assertEqual(result['decisions'][0]['status'],'unresolved')
        self.assertEqual(result['decisions'][0]['reason'],'quoted_source_does_not_entail_directed_claim')

    def test_information_about_is_not_a_direct_support_relation(self):
        from extraction.services.gliner_identity_classifier import infer_relation_claims,RELATION_SUPPORT_LABELS
        claim=dict(id='r',head='A',tail='B',predicate='supports',source='A provides information about B.')
        support=dict(relation_support=[dict(label=k,confidence=.97 if k=='affirmed' else .01) for k in RELATION_SUPPORT_LABELS])
        role=dict(source_relation_kind=[dict(label=k,confidence=v) for k,v in kind_proof(claim,False)['relation_kind_scores'][0].items()])
        predictor=Mock();predictor.classify_text.side_effect=[support,support,role,role]
        result=infer_relation_claims([claim],predictor,lambda claims:[entailment_proof(c) for c in claims])
        self.assertEqual(result['decisions'][0]['status'],'unresolved')
        self.assertEqual(result['decisions'][0]['reason'],'information_about_or_no_direct_relation')

    def test_source_entailment_rejects_changed_source_incomplete_and_nonfinite_scores(self):
        from extraction.services.gliner_identity_classifier import source_entailment_supported
        claim=dict(id='c',head='A',tail='B',predicate='part of',source='A is part of B.')
        proof=entailment_proof(claim)
        self.assertTrue(source_entailment_supported(proof,'affirmed',claim))
        self.assertFalse(source_entailment_supported(proof,'affirmed',dict(claim,source='A and B.')))
        proof['affirmed'].pop()
        self.assertFalse(source_entailment_supported(proof,'affirmed',claim))
        proof=entailment_proof(claim);proof['affirmed'][0]['entailment']=float('nan')
        self.assertFalse(source_entailment_supported(proof,'affirmed',claim))

    def test_passage_link_requires_specific_subject_in_both_orders(self):
        from extraction.services.gliner_identity_classifier import infer_passage_links,PASSAGE_LINK_LABELS
        predictor=Mock()
        def raw(score):
            return dict(passage_link=[dict(label=k,confidence=score if k=='specific_subject_link' else (1-score)/3) for k in PASSAGE_LINK_LABELS])
        predictor.classify_text.side_effect=[raw(.99),raw(.99),raw(.78),raw(.99)]
        pairs=[dict(id='positive',source='A named interface',target='This device supports a named interface.'),
               dict(id='generic',source='Generic fragment',target='Another generic fragment')]
        result=infer_passage_links(pairs,predictor)
        self.assertEqual([d['accepted'] for d in result['decisions']],[True,False])
        self.assertEqual(predictor.classify_text.call_count,4)

    def test_relation_claim_review_rejects_absent_source_endpoint(self):
        from extraction.services.gliner_identity_classifier import infer_relation_claims
        predictor=Mock()
        with self.assertRaises(ValueError):
            infer_relation_claims([dict(id='r',head='Absent',tail='Robot B',predicate='part of',source='Robot B exists.')],predictor)
        predictor.classify_text.assert_not_called()
