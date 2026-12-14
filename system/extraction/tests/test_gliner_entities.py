from types import SimpleNamespace
from unittest.mock import Mock, patch
from django.test import SimpleTestCase
from extraction.services.document_graph_service import projection


class GLiNEREntityTests(SimpleTestCase):










    def structure_classifier(self,**scores):
        predictor=Mock()
        predictor.classify_text.return_value={'source_relation':[
            dict(label=k,confidence=v) for k,v in scores.items()]}
        opposite=dict(scores,supported=scores.get('disputed',0),disputed=scores.get('supported',0))
        reverse={'source_relation':[dict(label=k,confidence=v) for k,v in opposite.items()]}
        predictor.classify_text.side_effect=[predictor.classify_text.return_value]*2+[reverse]*2
        return predictor

    def test_structure_review_uses_whole_sources_without_ner_and_keeps_endpoint_roles(self):
        from extraction.services.gliner_entity_service import infer_structure_pairs
        predictor=self.structure_classifier(supported=.98,disputed=.01,uncertain=.01)
        pair=dict(id='next',kind='NEXT',left='First source',right='Second source')
        result=infer_structure_pairs([pair],predictor)['decisions'][0]
        self.assertEqual(result['status'],'supported')
        predictor.inference.assert_not_called()
        inputs=[c.args[0] for c in predictor.classify_text.call_args_list]
        for text in inputs[:2]:
            self.assertIn('NEXT(A, B)',text)
            self.assertIn('Source A quotation: First source',text)
            self.assertIn('Source B quotation: Second source',text)
            self.assertNotIn('[Source boundary]',text)
        self.assertLess(inputs[0].index('Source A quotation:'),inputs[0].index('Source B quotation:'))
        self.assertGreater(inputs[1].index('Source A quotation:'),inputs[1].index('Source B quotation:'))
        self.assertIn('Source A quotation: Second source',inputs[2])
        self.assertIn('Source B quotation: First source',inputs[2])

    def test_structure_review_retains_low_scores_without_confirming_relation(self):
        from extraction.services.gliner_entity_service import infer_structure_pairs
        predictor=self.structure_classifier(supported=.85,disputed=.05,uncertain=.1)
        decision=infer_structure_pairs([dict(id='pair',kind='NEXT',left='First',right='Second')],predictor)['decisions'][0]
        self.assertEqual(decision['status'],'unresolved')
        self.assertEqual(decision['supported'],.85)
        self.assertEqual(decision['reason'],'below_acceptance_threshold')
        self.assertEqual(decision['raw_outputs'][0],predictor.classify_text.return_value)

    def test_structure_review_can_dispute_and_distinguishes_uncertainty(self):
        from extraction.services.gliner_entity_service import infer_structure_pairs
        pair=dict(id='pair',kind='CONTAINS',left='Heading',right='Paragraph')
        predictor=self.structure_classifier(supported=.01,disputed=.98,uncertain=.01)
        self.assertEqual(infer_structure_pairs([pair],predictor)['decisions'][0]['status'],'disputed')
        predictor=self.structure_classifier(supported=.01,disputed=.01,uncertain=.98)
        decision=infer_structure_pairs([pair],predictor)['decisions'][0]
        self.assertEqual(decision['status'],'unresolved')
        self.assertEqual(decision['reason'],'model_uncertain')

    def test_structure_review_presentation_disagreement_abstains(self):
        from extraction.services.gliner_entity_service import infer_structure_pairs
        predictor=self.structure_classifier(supported=.98,disputed=.01,uncertain=.01)
        predictor.classify_text.side_effect=[predictor.classify_text.return_value,
            self.structure_classifier(supported=.01,disputed=.98,uncertain=.01).classify_text.return_value]*2
        decision=infer_structure_pairs([dict(id='pair',kind='NEXT',left='First',right='Second')],predictor)['decisions'][0]
        self.assertEqual(decision['status'],'unresolved')
        self.assertEqual(decision['reason'],'presentation_disagreement')

    def test_structure_review_rejects_blanket_support_in_both_directions(self):
        from extraction.services.gliner_entity_service import infer_structure_pairs
        predictor=self.structure_classifier(supported=.999,disputed=.0005,uncertain=.0005)
        predictor.classify_text.side_effect=None
        decision=infer_structure_pairs([dict(id='pair',kind='NEXT',left='First',right='Second')],predictor)['decisions'][0]
        self.assertEqual(decision['status'],'unresolved')
        self.assertEqual(decision['reason'],'relation_direction_not_distinguished')

    def test_structure_http_adapter_accepts_classifier_and_rejects_wrong_checkpoint(self):
        from extraction.services.gliner_entity_service import request_structure_pairs, structure_review_policy
        from extraction import STRUCTURE_REVIEW_SCHEMA
        policy=structure_review_policy()
        pair=dict(id='pair',kind='NEXT',left='First',right='Second')
        payload=dict(model=policy['model'],revision=policy['revision'],schema=STRUCTURE_REVIEW_SCHEMA,
            inference_policy=policy,decisions=[dict(id='pair',status='unresolved')])
        with patch('requests.post') as post:
            post.return_value.json.return_value=payload
            self.assertEqual(request_structure_pairs([pair]),payload)
            self.assertTrue(post.call_args.args[0].endswith('/rag/gliner_structure'))
            for field in ('model','revision','schema','inference_policy'):
                post.return_value.json.return_value=dict(payload,**{field:'wrong'})
                with self.assertRaises(ValueError):request_structure_pairs([pair])

    def test_structure_review_rejects_missing_scores_and_invalid_sources(self):
        from extraction.services.gliner_entity_service import infer_structure_pairs
        predictor=self.structure_classifier(supported=.98)
        with self.assertRaises(ValueError):
            infer_structure_pairs([dict(id='pair',kind='NEXT',left='First',right='Second')],predictor)
        for changes in ({'left':''},{'right':'a'*1801},{'kind':'invented'}):
            with self.assertRaises(ValueError):
                infer_structure_pairs([dict(dict(id='pair',kind='NEXT',left='First',right='Second'),**changes)],predictor)








    def test_only_mentions_from_page_headers_and_footers_are_withheld(self):
        leaves=[dict(chunk_id=kind,text='ABC',layout_type=kind,node_id='root',ancestor_ids=['root'])
                for kind in ('page_header','page_footer','title','paragraph')]
        tree=dict(nodes=[dict(id='root',kind='document',parent_id=None)],leaves=leaves,source_fingerprint='test')
        entities=[dict(key=kind,source_id=kind,source_ids=[kind],start=0,end=3,name='ABC',
                       entity_type='ENTITY',confidence=.9) for kind in ('page_header','page_footer','title','paragraph')]
        tree['knowledge_graph']=dict(entities=entities,relations=[])
        run=SimpleNamespace(pk=1,version_id=2,version=SimpleNamespace(contract=SimpleNamespace(pk=3,company_id=4)))
        _,nodes,edges=projection(run,tree)
        self.assertEqual(sum(n.get('category')=='entity' for n in nodes),4)
        self.assertEqual({e['source_leaf_id'] for e in edges if e['type']=='MENTIONS'},{'title','paragraph'})

    def test_enrichment_preserves_sources_and_indexes(self):
        from extraction.services.layout_service import enrich_entity_graph
        tree=dict(source_fingerprint='x', nodes=[{'id':'root'}], leaves=[{'chunk_id':'u1','text':'ABC'}],
                  knowledge_graph={'relations':[{'predicate':'references'}],'source_relations':[]})
        run=SimpleNamespace(id=29,status='COMPLETED',total_pages=1,structure=tree,dense_points_count=129)
        extracted=dict(provider='gliner',status='complete',entities=[{'key':'mention'}],errors=[])
        def prepare(run,progress):
            run.structure['knowledge_graph']=dict(tree['knowledge_graph'],**extracted)
        with patch('extraction.services.layout_service.prepare_document',side_effect=prepare), \
             patch('extraction.services.document_graph_service.sync_graph',return_value={'status':'ready'}) as sync, \
             patch('extraction.services.layout_service.layout_repository.save_run') as save:
            enrich_entity_graph(run)
        for key,value in tree['leaves'][0].items():self.assertEqual(run.structure['leaves'][0][key],value)
        self.assertEqual(run.structure['nodes'],tree['nodes'])
        self.assertEqual(run.structure['knowledge_graph']['relations'],tree['knowledge_graph']['relations'])
        self.assertEqual(run.dense_points_count,129)
        self.assertEqual(run.status,'COMPLETED')
        sync.assert_called_once_with(run)
        save.assert_called_once_with(run,['structure'])

    def test_partial_enrichment_does_not_replace_saved_graph(self):
        from extraction.services.layout_service import enrich_entity_graph
        tree=dict(source_fingerprint='x')
        run=SimpleNamespace(id=29,status='COMPLETED',total_pages=1,structure=tree)
        with patch('extraction.services.layout_service.prepare_document',side_effect=RuntimeError('Model unavailable')), \
             patch('extraction.services.document_graph_service.sync_graph') as sync, \
             patch('extraction.services.layout_service.layout_repository.save_run') as save:
            with self.assertRaises(RuntimeError):enrich_entity_graph(run)
        self.assertIs(run.structure,tree)
        sync.assert_not_called()
        save.assert_not_called()














