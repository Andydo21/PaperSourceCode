from unittest.mock import Mock, patch

from django.test import SimpleTestCase, override_settings

from extraction.services import contract_pipeline_service as service


def leaf(chunk_id, section, position, text=None):
    return dict(chunk_id=chunk_id, text=text or f'Passage {chunk_id}.', heading_path=['Manual', section],
                ancestor_ids=['root', section], reading_document_position=position)


class SectionExpansionTests(SimpleTestCase):
    def setUp(self):
        self.tree = dict(graph_index=dict(status='ready'), nodes=[
            dict(id='root', kind='document'), dict(id='S', kind='section'), dict(id='T', kind='section')],
            leaves=[leaf('a', 'S', 1), leaf('b', 'S', 2), leaf('c', 'S', 9), leaf('d', 'T', 10)])

    def selected(self, logit, **settings):
        with override_settings(**settings):
            chosen, _ = service.structural_retrieve('q', self.tree, seeds=[dict(chunk_id='a', neural_logit=logit)])
        return {c['chunk_id']: c['expansion_reason'] for c in chosen}

    def test_relevant_seed_brings_its_section_only(self):
        self.assertEqual(self.selected(1.0), dict(a='query_match', b='section_context', c='section_context'))

    def test_seed_below_zero_or_unscored_stays_alone(self):
        self.assertEqual(self.selected(-0.5), dict(a='query_match'))
        self.assertEqual(self.selected(None), dict(a='query_match'))

    def test_budget_takes_nearest_passages_first(self):
        cost = len('Passage b.') + len('Manual > S') + 180
        self.assertEqual(self.selected(1.0, A2_SECTION_CONTEXT_CHARS=cost), dict(a='query_match', b='section_context'))


class SingleReferenceCheckTests(SimpleTestCase):
    def tree(self):
        text = 'Intro. The following table lists values. End.'
        proposals = [dict(from_id='s', to_id=t, link_method='described_similarity', from_quote='following table',
                          from_char_start=11, from_char_end=26) for t in ('t1', 't2')]
        return dict(leaves=[dict(chunk_id='s', text=text), dict(chunk_id='t1', text='Table A'), dict(chunk_id='t2', text='Table B')],
                    knowledge_graph=dict(document_relations=dict(reference_proposals=proposals)))

    def test_each_pair_is_checked_in_its_own_call(self):
        model = Mock(side_effect=lambda task, payload: dict(decisions=[dict(id=p['id'], refers=p['passage'] == 'Table A')
                                                                      for p in payload['pairs']]))
        confirmed, state = service.confirm_described_references(self.tree(), [('s', 't1'), ('s', 't2')], request_model=model)
        self.assertEqual((confirmed, state), ({('s', 't1')}, 'ready'))
        self.assertEqual([len(call.args[1]['pairs']) for call in model.call_args_list], [1, 1])

    def test_one_failed_call_leaves_that_pair_unconfirmed(self):
        def model(task, payload):
            if payload['pairs'][0]['passage'] == 'Table B':
                raise service.QwenGatewayError('Offline')
            return dict(decisions=[dict(id=payload['pairs'][0]['id'], refers=True)])
        confirmed, state = service.confirm_described_references(self.tree(), [('s', 't1'), ('s', 't2')], request_model=model)
        self.assertEqual((confirmed, state), ({('s', 't1')}, 'partial'))


@override_settings(A2_INFERENCE_CACHE_ENABLED=False)
class QueryTranslationTests(SimpleTestCase):
    tree = dict(leaves=[dict(text='Tighten the bolt to 25 Nm.'), dict(text='Torque table.')])

    def translate(self, query_language):
        chat = Mock(return_value=' What torque? ')
        with patch.object(service, '_vllm_base_url', return_value='http://qwen/v1'), patch.object(service, '_chat', chat), \
             patch('extraction.services.language_service.language', side_effect=lambda t: query_language if t == 'Lực siết?' else 'en'):
            return service.query_in_document_language('Lực siết?', self.tree), chat

    def test_question_in_another_language_is_translated_into_the_document_language(self):
        text, chat = self.translate('vi')
        self.assertEqual(text, 'What torque?')
        self.assertIn('English', chat.call_args.args[1][0]['content'])

    def test_same_language_needs_no_call(self):
        text, chat = self.translate('en')
        self.assertIsNone(text)
        chat.assert_not_called()


class AnswerLanguageTests(SimpleTestCase):
    def sent(self, query):
        """Messages and schema that reach the model for one request_qwen call."""
        captured = {}

        def fake(base_url, task, payload):
            captured['messages'] = service._messages_in_answer_language([
                dict(role='system', content='Answer in Vietnamese. Viết bằng tiếng Việt có dấu.'),
                dict(role='user', content='SOURCE PASSAGES: Hợp đồng lập bằng tiếng Việt.\nQUESTION:\n' + query
                     + '\nViết các câu trả lời bằng tiếng Việt, không chép lại câu hỏi và không trả lời bằng tiếng Anh.'),
                dict(role='assistant', content='Trả lời bằng tiếng Việt')], service._ANSWER_QUERY.get())
            captured['schema'] = service._in_answer_language(dict(description='Một câu trả lời bằng tiếng Việt.', pattern='x'))
            return {}
        with patch.object(service, '_vllm_base_url', return_value='http://qwen/v1'), \
             patch.object(service, '_request_openai_compatible', side_effect=fake):
            service.request_qwen('contract_qa', dict(query=query))
        return captured

    def test_english_question_gets_english_instructions_but_sources_and_question_keep_their_text(self):
        sent = self.sent('Which language is the contract written in? Is it in Vietnamese?')
        system, user, assistant = (m['content'] for m in sent['messages'])
        self.assertEqual(system, 'Answer in English. Viết bằng English.')
        self.assertIn('Hợp đồng lập bằng tiếng Việt.', user)
        self.assertIn('Is it in Vietnamese?', user)
        self.assertTrue(user.endswith('Viết các câu trả lời bằng English, không chép lại câu hỏi.'))
        self.assertEqual(assistant, 'Trả lời bằng tiếng Việt')
        self.assertEqual(sent['schema'], dict(description='Một câu trả lời bằng English.', pattern='x'))

    def test_vietnamese_question_keeps_the_prompts(self):
        sent = self.sent('Hợp đồng được lập bằng ngôn ngữ nào?')
        self.assertEqual(sent['messages'][0]['content'], 'Answer in Vietnamese. Viết bằng tiếng Việt có dấu.')


class AnswerGenerationBugfixTests(SimpleTestCase):
    def test_parse_json_object_allows_raw_control_characters_in_strings(self):
        raw = '{"claims": [{"answer": "Line 1\nLine 2", "evidence_ids": ["E1"]}]}'
        parsed = service._parse_json_object(raw)
        self.assertEqual(parsed['claims'][0]['answer'], 'Line 1\nLine 2')

    def test_render_cited_claims_rejects_punctuation_only_answer_and_uses_english_abstention(self):
        evidence = [dict(evidence_id='E1', text='Three strategies are shown.')]
        with self.assertRaises(service.QwenGatewayError):
            service.render_cited_claims(dict(insufficient_evidence=False, claims=[dict(text='[', evidence_ids=['E1'])]), evidence)
        token = service._ANSWER_LANGUAGE.set('English')
        try:
            abstained = service.render_cited_claims(dict(insufficient_evidence=True, claims=[]), evidence)
        finally:
            service._ANSWER_LANGUAGE.reset(token)
        self.assertIn('Insufficient evidence', abstained)

    def test_unsent_figure_ids_are_excluded_from_decoding_schema_enum(self):
        import json
        evidence = [
            dict(evidence_id='E1', layout_type='figure', text='Table 2 caption'),
            dict(evidence_id='E2', layout_type='paragraph', text='Supported fact.'),
        ]
        captured = {}
        def fake_chat(base_url, messages, **kwargs):
            captured['schema'] = kwargs.get('json_schema')
            return json.dumps(dict(insufficient_evidence=False,
                claims=[dict(answer='Supported fact.', evidence_ids=['E2'], quotes=[], source_limit='')],
                answer_notes=[]))
        with patch.object(service, '_chat', side_effect=fake_chat):
            service._request_openai_compatible('http://unused', 'contract_qa', dict(
                query='What is the fact?', evidence=evidence, use_images=False,
                source_pods=True, check_completeness=True, inline_review=True, answer_format='cited_claims'))
        enum_ids = captured['schema']['properties']['claims']['items']['properties']['evidence_ids']['items']['enum']
        self.assertEqual(enum_ids, ['E2'])

    def test_abstention_reconsideration_allows_keeping_empty_claims(self):
        from question_answering.services.knowledge_answer_service import generate_checked_answer
        seen = []
        def model(task, payload):
            seen.append(payload)
            return dict(answer='Insufficient evidence.', insufficient_evidence=True)
        res = generate_checked_answer(dict(query='How many Boeing tweets?', evidence=[dict(evidence_id='E1', text='Germanwings 500k.')]), request_model=model)
        self.assertEqual(res['generation_status'], 'abstained')
        self.assertIn('keep claims=[]', seen[1]['repair_feedback'])

    def test_render_source_pods_dedups_text_omits_default_evidence_kind_and_compacts_merged_cells(self):
        from question_answering.services.knowledge_answer_service import answer_source_pods, render_source_pods
        from evaluation.ablation_adapters import fill_merged_rows
        sources = [
            dict(evidence_id='E1', document_id=1, version_id=1, original_name='doc.pdf', evidence_kind='document',
                 text='Duplicate paragraph text.'),
            dict(evidence_id='E2', document_id=1, version_id=1, original_name='doc.pdf', evidence_kind='document',
                 text='Duplicate   paragraph text.'),
            dict(evidence_id='E3', document_id=1, version_id=1, original_name='doc.pdf', evidence_kind='document',
                 text='Group Item Value\nA X 1\n Y 2',
                 structure_metadata=dict(
                     table_rows=[['Group', 'Item', 'Value'], ['A', 'X', '1'], ['', 'Y', '2']],
                     table_cells=[
                         dict(row=1, column=1, header=True), dict(row=1, column=2, header=True), dict(row=1, column=3, header=True),
                         dict(row=2, column=1, rowspan=2, colspan=1),
                     ],
                 )),
        ]
        rendered = render_source_pods(answer_source_pods(sources, {}))
        self.assertEqual(rendered.count('Duplicate'), 1)
        self.assertNotIn('"evidence_kind":"document"', rendered)
        self.assertIn('"merged_cells":["r2c1:2x1"]', rendered)
        filled = fill_merged_rows(rendered)
        self.assertIn('| A | Y | 2 |', filled)

    def test_source_pods_omits_empty_scope_json_and_planner_prompt_decomposes_ratios(self):
        import json
        captured = {}
        def fake_chat(base_url, messages, **kwargs):
            captured['messages'] = messages
            return json.dumps(dict(insufficient_evidence=False,
                claims=[dict(answer='Ok.', evidence_ids=['E1'], quotes=[], source_limit='')],
                answer_notes=[]))
        with patch.object(service, '_chat', side_effect=fake_chat):
            service._request_openai_compatible('http://unused', 'contract_qa', dict(
                query='Test?', evidence=[dict(evidence_id='E1', text='Fact.')], use_images=False,
                source_pods=True, check_completeness=True, inline_review=True, answer_format='cited_claims'))
        self.assertNotIn('\nSCOPE:\n{}', captured['messages'][-1]['content'])
        self.assertIn('<=180 chars', captured['messages'][0]['content'])
