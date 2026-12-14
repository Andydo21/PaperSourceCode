"""Unit & integration tests for EXP.docx runners E5, E6, E7, and E9."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

from evaluation.exp_protocol import (
    bootstrap_ci,
    cohen_kappa,
    exact_mcnemar,
    make_log_record,
    validate_log_record,
)
from evaluation.runners.e5_unseen_tables import build_e5_prompt, init_kit, report_e5, validate_e5
from evaluation.runners.e7_human_eval import _neutral_ids, adjudicate_e7, score_e7
from evaluation.runners.e9_reference_robustness import (
    evaluate_predictions,
    run_r0_regex_exact,
    run_r1_gliner_exact,
    run_r2_current_linker,
    run_r3_confirmed_linker,
)


class ExpProtocolTests(unittest.TestCase):
    def test_log_schema_and_stats(self):
        rec = make_log_record(experiment_id='E5', config_id='E5-D', question_id='Q1')
        self.assertEqual(validate_log_record(rec)['experiment_id'], 'E5')
        ci = bootstrap_ci([1, 1, 0, 1, 1], n_boot=200, seed=1)
        self.assertAlmostEqual(ci['mean'], 0.8)
        self.assertLessEqual(ci['low'], ci['mean'])
        self.assertGreaterEqual(ci['high'], ci['mean'])
        mc = exact_mcnemar([1, 1, 1, 1, 0], [0, 0, 0, 0, 0])
        self.assertEqual(mc['a_only'], 4)
        self.assertAlmostEqual(mc['p_value'], 0.125)
        self.assertAlmostEqual(cohen_kappa(['a', 'b', 'a', 'b'], ['a', 'b', 'a', 'b']), 1.0)


class E5ValidationAndPromptTests(unittest.TestCase):
    def test_doc_leakage_and_dual_verification_gates(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            init_kit(out)
            # Write two questions sharing one doc across dev and test -> must fail validation
            rows = [
                dict(question_id='Q1', document_id='UNSEEN-01', split='dev', question='What is payload?',
                     reference_answer='5 kg', subject='IRB 1200', attribute='payload', value='5', unit='kg',
                     condition='standard', source_region='p3:t1', has_merged_cells='true',
                     has_multi_level_headers='true', has_footnotes='false',
                     annotator_1_verified='true', annotator_2_verified='true', adjudication_status='resolved', notes=''),
                dict(question_id='Q2', document_id='UNSEEN-01', split='test', question='What is reach?',
                     reference_answer='900 mm', subject='IRB 1200', attribute='reach', value='900', unit='mm',
                     condition='standard', source_region='p3:t1', has_merged_cells='true',
                     has_multi_level_headers='false', has_footnotes='true',
                     annotator_1_verified='true', annotator_2_verified='false', adjudication_status='pending', notes=''),
            ]
            with (out / 'E5_questions.csv').open('w', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
            (out / 'E5_gold_evidence.jsonl').write_text(
                '\n'.join(json.dumps(dict(question_id=r['question_id'], gold_evidence=[], retrieved_evidence=[])) for r in rows),
                encoding='utf-8',
            )
            res = validate_e5(out)
            self.assertFalse(res['ok'])
            self.assertTrue(any('Document leakage' in e for e in res['errors']))
            self.assertTrue(any('dual human verification' in e for e in res['errors']))

    def test_e5_four_formats_and_report(self):
        item = dict(
            evidence_id='u1:b1', document_id='UNSEEN-01', version=1, page=3, region=[0, 0, 100, 100],
            scope='Specs', breadcrumb=['Manual', 'Specs'], links=[],
            text='Model | Payload\nGP7 | 7 kg',
            table=dict(columns=['Model', 'Payload'], rows=[['GP7', '7 kg']]),
        )
        prompts = {mid: build_e5_prompt('Payload?', [item], mid)[1]['content'] for mid in ('E5-A', 'E5-B', 'E5-C', 'E5-D')}
        self.assertIn('Model: GP7; Payload: 7 kg', prompts['E5-B'])
        self.assertIn('Manual > Specs', prompts['E5-C'])
        self.assertIn('| Model | Payload |', prompts['E5-C'])
        self.assertIn('"scope":"Specs"', prompts['E5-D'])

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            raw = [
                make_log_record(experiment_id='E5', config_id='E5-A', question_id='Q1', evidence_mode='gold',
                                grade='wrong', leaked_claims=1, required_evidence_recall=1.0,
                                prompt_tokens=100, latency_ms=50, has_merged_cells=True,
                                has_multi_level_headers=True, has_footnotes=False),
                make_log_record(experiment_id='E5', config_id='E5-D', question_id='Q1', evidence_mode='gold',
                                grade='correct', leaked_claims=0, required_evidence_recall=1.0,
                                prompt_tokens=120, latency_ms=55, has_merged_cells=True,
                                has_multi_level_headers=True, has_footnotes=False),
            ]
            (out / 'E5_raw_results.jsonl').write_text('\n'.join(json.dumps(r) for r in raw), encoding='utf-8')
            summary = report_e5(out)
            self.assertTrue(any(r['subgroup'] == 'merged_cells' and r['config_id'] == 'E5-D' for r in summary))
            self.assertIn('E5-D vs E5-A', (out / 'E5_error_analysis.md').read_text(encoding='utf-8'))


class E7AdjudicateAndScoreTests(unittest.TestCase):
    def test_adjudicate_and_score_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            fields = ['blind_id', 'question_id', 'stratum', 'question', 'reference_answer',
                      'source_evidence_excerpt', 'candidate_answer', 'citations', 'label',
                      'leaked_claims', 'missing_info_items', 'unsupported_citations', 'cited_claims_total', 'note']
            base1 = dict(blind_id='E7_001', question_id='P001', stratum='G3', question='Q', reference_answer='A',
                         source_evidence_excerpt='S', candidate_answer='A', citations='c1',
                         leaked_claims='0', missing_info_items='0', unsupported_citations='0', cited_claims_total='1', note='')
            base2 = dict(base1, blind_id='E7_002')
            for fname, labels in (('E7_annotator_1.csv', ('correct', 'wrong')), ('E7_annotator_2.csv', ('correct', 'partial'))):
                with (out / fname).open('w', encoding='utf-8-sig', newline='') as f:
                    w = csv.DictWriter(f, fieldnames=fields)
                    w.writeheader()
                    w.writerow(dict(base1, label=labels[0]))
                    w.writerow(dict(base2, label=labels[1]))
            (out / 'E7_blind_key.json').write_text(json.dumps(dict(seed=1, total_items=2, key={
                'E7_001': dict(source_run='E3_qwen7b', config_id='E3_qwen7b:F', arm='F', generator='qwen', question_id='P001', stratum='G3', llm_grade='correct'),
                'E7_002': dict(source_run='E3_qwen7b', config_id='E3_qwen7b:B', arm='B', generator='qwen', question_id='P001', stratum='G3', llm_grade='wrong'),
            })), encoding='utf-8')
            n_dis = adjudicate_e7(out)
            self.assertEqual(n_dis, 1)
            # Fill adjudication resolution
            rows = list(csv.DictReader((out / 'E7_adjudication.csv').open(encoding='utf-8-sig')))
            rows[0]['adjudicated_label'] = 'wrong'
            rows[0]['adjudicated_leaked_claims'] = '1'
            rows[0]['adjudicated_unsupported_citations'] = '1'
            rows[0]['adjudicated_cited_claims_total'] = '1'
            with (out / 'E7_adjudication.csv').open('w', encoding='utf-8-sig', newline='') as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
            res = score_e7(out)
            self.assertEqual(res['n'], 2)
            self.assertAlmostEqual(res['hum_llm_kappa'], 1.0)
            self.assertIn('Paired McNemar Tests', (out / 'E7_agreement_report.md').read_text(encoding='utf-8'))


class E7MaskTests(unittest.TestCase):
    def test_pods_and_flat_ids_become_same_neutral_shape(self):
        row = _neutral_ids(dict(
            source_evidence_excerpt='[a3:v1000001:r1000024:block:1001547:1:0] x || [flat:v1:c7] y',
            candidate_answer='see flat:v1:c7',
            citations='flat:v1:c7, a3:v1000001:r1000024:block:1001547:1:0',
        ))
        self.assertEqual(row['source_evidence_excerpt'], '[S1] x || [S2] y')
        self.assertEqual(row['candidate_answer'], 'see S2')
        self.assertEqual(row['citations'], 'S2, S1')


class E9ReferenceBaselinesTests(unittest.TestCase):
    def test_r0_r1_r2_r3_and_metrics(self):
        blocks = [
            dict(id='b1', text='See Table 2 and *1 for torque limits.', layout='paragraph'),
            dict(id='b1b', text='Also check the following table for operating limits.', layout='paragraph'),
            dict(id='b2', text='Table 2: Torque specification for GP7 robot.', layout='figure_caption'),
            dict(id='b3', text='*1: Measured at 25 C ambient temperature.', layout='footnote'),
            dict(id='b4', text='Table of Contents', layout='page_header'),
        ]
        gspans = [
            dict(block_id='b1', start=4, end=11, text='Table 2', kind='table', number='2', identifiers=[['table', '2']], confidence=0.95, direction=None, role='reference'),
            dict(block_id='b1b', start=11, end=30, text='the following table', kind='table', number=None, identifiers=[['table', None]], confidence=0.75, direction='later', role='reference'),
            dict(block_id='b2', start=0, end=7, text='Table 2', kind='table', number='2', identifiers=[['table', '2']], confidence=0.98, direction=None, role='label'),
        ]
        gold = [
            dict(mention_id='m1', block_id='b1', start=4, end=11, text='Table 2', kind='table', is_numbered=True, gold_target_block_id='b2'),
            dict(mention_id='m2', block_id='b1', start=16, end=18, text='*1', kind='footnote', is_numbered=True, gold_target_block_id='b3'),
            dict(mention_id='m3', block_id='b1b', start=11, end=30, text='the following table', kind='table', is_numbered=False, gold_target_block_id='b2'),
        ]
        r0 = run_r0_regex_exact(blocks)
        r1 = run_r1_gliner_exact(blocks, gspans)
        r2 = run_r2_current_linker(blocks, gspans)
        r3 = run_r3_confirmed_linker(blocks, gspans, confirm_fn=lambda src, tgt, lk: tgt.get('id') == 'b2')

        m0 = evaluate_predictions(gold, r0, 'all')
        m1 = evaluate_predictions(gold, r1, 'all')
        m2 = evaluate_predictions(gold, r2, 'all')
        m3 = evaluate_predictions(gold, r3, 'all')
        self.assertEqual(m0['link_tp'], 2)  # regex catches Table 2 and *1, misses numberless
        self.assertEqual(m1['link_tp'], 1)  # GLiNER exact misses *1 symbol and numberless
        self.assertEqual(m2['link_tp'], 3)  # v7 catches Table 2, *1 symbol, and numberless
        self.assertEqual(m3['confirm_calls'], 1)
        self.assertEqual(m3['link_tp'], 3)
        # Verify R3 drops unconfirmed uncertain reference while keeping certain links
        r3_reject = run_r3_confirmed_linker(blocks, gspans, confirm_fn=lambda src, tgt, lk: False)
        self.assertEqual(evaluate_predictions(gold, r3_reject, 'all')['link_tp'], 2)
        # A failed confirmation (None) drops the link but is reported as an error, not as a rejection
        r3_err = run_r3_confirmed_linker(blocks, gspans, confirm_fn=lambda src, tgt, lk: None)
        self.assertEqual((r3_err['confirm_calls'], r3_err['confirm_errors']), (1, 1))
        self.assertEqual(r3_reject['confirm_errors'], 0)


if __name__ == '__main__':
    unittest.main()
