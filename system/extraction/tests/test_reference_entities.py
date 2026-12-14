from unittest.mock import Mock, patch
from django.test import SimpleTestCase
from extraction.services.gliner_entity_service import (
    REFERENCE_SCHEMA, cjk_aware_splitter, enrich_document_relations, footnote_mark_spans, infer_reference_entities, link_reference_entities,
    request_reference_entities,
)


def span(block, start, text, kind, number, direction=None):
    return dict(block_id=block, start=start, end=start+len(text), text=text, kind=kind, number=number,
                confidence=.9, direction=direction)


def embed(texts):
    """Stand-in for BGE-M3: unit word-count vectors, so shared words mean similarity."""
    vocab = sorted({w for t in texts for w in t.lower().replace(':', ' ').replace('.', ' ').replace(',', ' ').split()})
    out = []
    for t in texts:
        words = t.lower().replace(':', ' ').replace('.', ' ').replace(',', ' ').split()
        v = [words.count(w) for w in vocab]
        n = sum(x * x for x in v) ** .5 or 1
        out.append([x / n for x in v])
    return out


BLOCKS = [dict(id='p1', text='Figure 3 shows the filter model, see also Table 1.', layout='paragraph'),
          dict(id='c3', text='FIG. 3. RLC simulated model.', layout='figure_caption'),
          dict(id='t1', text='Table 1: Characteristics of the filters.', layout='table'),
          dict(id='s1', text='Step 1: Bend the ground strap.', layout='paragraph'),
          dict(id='s2', text='Re-check the gap after the previous step.', layout='paragraph')]


class LinkReferenceEntitiesTests(SimpleTestCase):
    def test_identifiers_link_and_opening_labels_are_registered(self):
        spans = [span('p1', 0, 'Figure 3', 'figure', '3'), span('p1', 42, 'Table 1', 'table', '1'),
                 span('c3', 0, 'FIG. 3', 'figure', '3'), span('t1', 0, 'Table 1', 'table', '1')]
        links, labels = link_reference_entities(BLOCKS, spans)
        self.assertEqual(labels, 2)
        self.assertEqual({(l['from_id'], l['to_id']) for l in links}, {('p1', 'c3'), ('p1', 't1')})
        figure = next(l for l in links if l['to_id'] == 'c3')
        self.assertEqual((figure['from_quote'], figure['to_quote'], figure['reference_type']), ('Figure 3', 'FIG. 3', 'references_figure'))
        self.assertEqual((figure['origin'], figure['review_status'], figure['link_method']),
                         ('gliner2_described_relation', 'unreviewed', 'identifier'))

    def test_paragraph_opening_with_a_reference_is_not_a_label(self):
        # "Figure 3 shows ..." opens a paragraph but is a reference, not the paragraph's own label.
        links, labels = link_reference_entities(BLOCKS, [span('p1', 0, 'Figure 3', 'figure', '3')])
        self.assertEqual((links, labels), ([], 0))

    def test_reference_without_number_follows_its_reading_direction(self):
        spans = [span('s1', 0, 'Step 1', 'step', '1'), span('s2', 22, 'the previous step', 'step', None, 'earlier')]
        links, _ = link_reference_entities(BLOCKS, spans, embed)
        self.assertEqual([(l['from_id'], l['to_id'], l['link_method']) for l in links], [('s2', 's1', 'described_similarity')])
        later = [span('s1', 0, 'Step 1', 'step', '1'), span('s2', 22, 'the previous step', 'step', None, 'later')]
        # nothing later: the other side is searched, still an uncertain (described) link
        self.assertEqual([(l['from_id'], l['to_id'], l['link_method']) for l in link_reference_entities(BLOCKS, later, embed)[0]],
                         [('s2', 's1', 'described_similarity')])

    def test_unknown_identifier_and_self_label_create_no_link(self):
        spans = [span('c3', 0, 'FIG. 3', 'figure', '3'), span('p1', 0, 'Figure 9', 'figure', '9')]
        self.assertEqual(link_reference_entities(BLOCKS, spans)[0], [])


class EnrichDocumentRelationsTests(SimpleTestCase):
    def leaves(self):
        return [dict(chunk_id='c3', text='FIG. 3. RLC simulated model.', layout_type='figure_caption', reading_document_position=2),
                dict(chunk_id='p1', text='Figure 3 shows the filter model.', layout_type='paragraph', reading_document_position=1),
                dict(chunk_id='h', text='Journal header', layout_type='page_header', reading_document_position=0)]

    def test_blocks_go_in_reading_order_and_links_become_proposals(self):
        seen = []
        def runtime(blocks):
            seen.append([b['id'] for b in blocks])
            return dict(schema=REFERENCE_SCHEMA, spans=[span('p1', 0, 'Figure 3', 'figure', '3'), span('c3', 0, 'FIG. 3', 'figure', '3')])
        old = dict(from_id='p1', to_id='c3', origin='gliner2_described_relation')
        other = dict(from_id='p1', to_id='x', origin='gliner_relex_source_span')
        out = enrich_document_relations(dict(leaves=self.leaves()), dict(status='complete', source_relations=[old, other]), runtime)
        self.assertEqual(seen, [['p1', 'c3']])  # reading order, page header left out
        self.assertEqual(out['source_relations'], [other])  # earlier references are replaced, others kept
        report = out['document_relations']
        self.assertEqual((report['status'], report['metrics']), ('complete', dict(pairs=1, spans=2, labels=1)))
        self.assertEqual([(p['from_id'], p['to_id']) for p in report['reference_proposals']], [('p1', 'c3')])

    def test_document_without_text_blocks_is_empty(self):
        runtime = Mock()
        out = enrich_document_relations(dict(leaves=[]), dict(status='complete'), runtime)
        self.assertEqual(out['document_relations']['status'], 'empty')
        runtime.assert_not_called()


class InferReferenceEntitiesTests(SimpleTestCase):
    def test_spans_are_read_and_only_numberless_ones_get_a_direction(self):
        text = 'See Figure 3 and the previous step.'
        model = Mock()
        model.extract_entities.return_value = {'entities': {'reference to a figure': [
            dict(text='Figure 3', start=4, end=12, confidence=.8),
            dict(text='the previous step', start=17, end=34, confidence=.7),
            dict(text='not in text', start=0, end=3, confidence=.9)]}}
        model.extract_json.side_effect = lambda t, schema, threshold: {'identifier': [
            dict(kind='figure', number='3') if t == 'Figure 3' else dict(kind='step', number=None)]}
        model.classify_text.return_value = {'direction': [dict(label='earlier', confidence=.8), dict(label='later', confidence=.2)]}
        out = infer_reference_entities([dict(id='b', text=text)], model)
        self.assertEqual(out['schema'], REFERENCE_SCHEMA)
        self.assertEqual([(s['text'], s['kind'], s['number'], s['direction']) for s in out['spans']],
                         [('Figure 3', 'figure', '3', None), ('the previous step', 'step', None, 'earlier')])
        self.assertEqual(model.classify_text.call_count, 1)

    def test_only_caption_like_blocks_are_also_searched_for_their_own_label(self):
        model = Mock()
        model.extract_entities.return_value = {'entities': {}}
        infer_reference_entities([dict(id='p', text='See Bảng 2.', layout='paragraph'),
                                  dict(id='t', text='Bảng 2: Thông số.', layout='table')], model)
        labels = [call.args[1] for call in model.extract_entities.call_args_list]
        self.assertNotIn('table number', labels[0])
        self.assertIn('table number', labels[1])

    def test_self_label_spans_take_their_kind_from_the_label(self):
        model = Mock()
        model.extract_entities.return_value = {'entities': {'table number': [dict(text='Bảng 2', start=0, end=6, confidence=.8)]}}
        model.extract_json.return_value = {'identifier': [dict(kind='reference', number='2')]}
        out = infer_reference_entities([dict(id='t', text='Bảng 2: Thông số.', layout='table')], model)
        self.assertEqual([(s['kind'], s['number'], s['role']) for s in out['spans']], [('table', '2', 'label')])
        model.classify_text.assert_not_called()

    def test_invalid_blocks_are_rejected(self):
        with self.assertRaises(ValueError):
            infer_reference_entities([dict(id='a', text='x'), dict(id='a', text='y')], Mock())

    def test_runtime_response_must_carry_the_current_schema(self):
        with patch('extraction.services.gliner_entity_service._request_runtime',
                   return_value=dict(schema='old', revision='r', spans=[])):
            with self.assertRaises(ValueError):
                request_reference_entities([dict(id='a', text='Figure 1')])


class ReferenceImprovementTests(SimpleTestCase):
    def test_caption_label_after_sub_panel_marks_is_registered(self):
        blocks = [dict(id='p', text='Results are shown in Figure 5.', layout='paragraph'),
                  dict(id='c', text='(a) (b) Figure 5. Sheet resistance versus temperature.', layout='figure_caption')]
        spans = [span('p', 21, 'Figure 5', 'figure', '5'), span('c', 8, 'Figure 5', 'figure', '5')]
        self.assertEqual([(l['from_id'], l['to_id']) for l in link_reference_entities(blocks, spans)[0]], [('p', 'c')])

    def test_footnote_marker_in_a_table_links_to_its_footnote_line(self):
        blocks = [dict(id='t', text='Cycle time (*2) 0.45sec', layout='table'),
                  dict(id='f', text='*1: Not sold everywhere. *2: Time required to move a 2kg payload.', layout='paragraph')]
        spans = [span('t', 12, '*2', 'footnote', '2'), span('f', 1, '1', 'footnote', '1'), span('f', 26, '2', 'footnote', '2')]
        links, labels = link_reference_entities(blocks, spans)
        self.assertEqual(labels, 2)
        self.assertEqual([(l['from_id'], l['to_id'], l['to_quote']) for l in links], [('t', 'f', '2')])

    def test_one_expression_can_reach_several_targets(self):
        blocks = [dict(id='p', text='See tables 5 and 6 for the flat surface.', layout='paragraph'),
                  dict(id='t5', text='Table 5: Ranges table.', layout='table'),
                  dict(id='t6', text='Table 6: Decision table.', layout='table')]
        multi = dict(span('p', 4, 'tables 5 and 6', 'table', '5'), identifiers=[['table', '5'], ['table', '6']])
        spans = [multi, span('t5', 0, 'Table 5', 'table', '5'), span('t6', 0, 'Table 6', 'table', '6')]
        self.assertEqual({l['to_id'] for l in link_reference_entities(blocks, spans)[0]}, {'t5', 't6'})

    def test_bare_reference_takes_the_nearest_of_equally_similar_items(self):
        blocks = [dict(id='s1', text='Step 1: Open the cover.', layout='paragraph'),
                  dict(id='s2', text='Step 2: Remove the screw.', layout='paragraph'),
                  dict(id='p', text='Repeat the previous step.', layout='paragraph')]
        spans = [span('s1', 0, 'Step 1', 'step', '1'), span('s2', 0, 'Step 2', 'step', '2'),
                 span('p', 7, 'the previous step', 'step', None, 'earlier')]
        flat = lambda texts: [[1.0] for _ in texts]  # every candidate equally similar
        self.assertEqual([l['to_id'] for l in link_reference_entities(blocks, spans, flat)[0]], ['s2'])

    def test_described_reference_prefers_the_matching_caption_over_the_nearest(self):
        blocks = [dict(id='t2', text='Table 2: Decision table, modified.', layout='table'),
                  dict(id='t3', text='Table 3: Ranges table, using revised values.', layout='table'),
                  dict(id='p', text='Slight changes in the decision table remain.', layout='paragraph')]
        spans = [span('t2', 0, 'Table 2', 'table', '2'), span('t3', 0, 'Table 3', 'table', '3'),
                 span('p', 22, 'decision table', 'table', None, 'earlier')]
        self.assertEqual([l['to_id'] for l in link_reference_entities(blocks, spans, embed)[0]], ['t2'])


class CjkAwareSplitterTests(SimpleTestCase):
    def test_cjk_characters_become_words_and_other_text_is_left_to_the_default(self):
        def default(text, lower=True):
            import re
            for m in re.finditer(r'\w+|\S', text):
                yield (m.group().lower() if lower else m.group()), m.start(), m.end()
        split = cjk_aware_splitter(default)
        text = '結果は表2とRLC図3。 Bảng 2'
        words = list(split(text))
        self.assertEqual([w for w, _, _ in words], ['結', '果', 'は', '表', '2', 'と', 'rlc', '図', '3', '。', 'bảng', '2'])
        self.assertTrue(all(text[a:b].lower() == w for w, a, b in words))


class SelfLabelRoleTests(SimpleTestCase):
    def test_a_label_span_is_never_used_as_a_reference(self):
        blocks = [dict(id='t2', text='Table 2: Decision table, modified.', layout='figure_caption'),
                  dict(id='t4', text='Table 4: Decision table, revised.', layout='figure_caption')]
        spans = [dict(span('t2', 0, 'Table 2', 'table', '2'), role='label'),
                 dict(span('t4', 0, 'Table 4', 'table', '4'), role='label'),
                 dict(span('t4', 9, 'Decision table', 'table', None, 'earlier'), role='label')]
        links, labels = link_reference_entities(blocks, spans, embed)
        self.assertEqual((links, labels), ([], 2))


class FootnoteMarkTests(SimpleTestCase):
    def test_marks_are_read_from_their_symbol_but_not_from_formulas_or_products(self):
        blocks = [dict(id='t', text='Cycle time (*2)\t0.45sec\nRepeatability (*3) 2*3=6', layout='table'),
                  dict(id='f', text='x^*2 + a*2', layout='formula')]
        self.assertEqual([(m['block_id'], m['text'], m['number']) for m in footnote_mark_spans(blocks)],
                         [('t', '*2', '2'), ('t', '*3', '3')])

    def test_a_table_mark_links_to_its_footnote_line_without_model_spans(self):
        leaves = [dict(chunk_id='t', text='Cycle time (*2) 0.45sec', layout_type='table', reading_document_position=0),
                  dict(chunk_id='f1', text='*1 : Not sold in some countries.', layout_type='text', reading_document_position=1),
                  dict(chunk_id='f2', text='*2 : Time required to move a 2kg payload.', layout_type='text', reading_document_position=2)]
        runtime = lambda blocks: dict(schema=REFERENCE_SCHEMA, spans=[])
        out = enrich_document_relations(dict(leaves=leaves), dict(status='complete'), runtime, embed)
        self.assertEqual([(p['from_id'], p['to_id'], p['reference_type']) for p in out['document_relations']['reference_proposals']],
                         [('t', 'f2', 'references_footnote')])




class CertainLinkFixTests(SimpleTestCase):
    """FINDINGS §41c: two wrong numbered links and three wrong numberless ones."""
    def test_a_citation_in_a_caption_is_not_its_label(self):
        blocks = [dict(id='cap', text='Figure2: Full plot of P_Q(r) as in [3].', layout='figure_caption'),
                  dict(id='p', text='the universality discovered in [3], by the model.', layout='paragraph')]
        spans = [dict(span('cap', 34, '[3]', 'reference', '3'), identifiers=[['reference', '3']]),
                 dict(span('p', 31, '[3]', 'reference', '3'), identifiers=[['reference', '3']])]
        links, _ = link_reference_entities(blocks, spans, embed=embed)
        self.assertEqual(links, [])

    def test_a_numberless_mention_inside_a_caption_is_not_a_pointer(self):
        blocks = [dict(id='t2', text='Table 2: Decision table, modified from ref. [3].', layout='figure_caption'),
                  dict(id='t4', text='Table 4: Decision table, using revised values.', layout='figure_caption'),
                  dict(id='p', text='There are slight changes in the decision table.', layout='paragraph')]
        spans = [span('t2', 0, 'Table 2', 'table', '2'), span('t4', 0, 'Table 4', 'table', '4'),
                 span('t4', 9, 'Decision table', 'table', None), span('p', 32, 'decision table', 'table', None)]
        links, _ = link_reference_entities(blocks, spans, embed=embed)
        self.assertEqual({l['from_id'] for l in links}, {'p'})   # the caption of Table 4 points nowhere


class UnlevelledHeadingTests(SimpleTestCase):
    def test_a_chart_title_without_a_level_does_not_hold_the_next_chapter(self):
        # MMLB-03: an unlevelled chart title became the parent of the next chapter heading.
        from extraction.services.document_structure_service import build_document_structure
        def title(i, text, level=None):
            return dict(chunk_id=i, text=text, layout_type='title', page_number=1,
                        **(dict(heading_level=level, heading_source='surya_html') if level else
                           dict(hierarchy_level_status='unspecified_by_layout')))
        records = [title('t1', 'Women and Men in STEM', 1), title('c1', '1. Diversity in the STEM workforce', 2),
                   dict(chunk_id='b1', text='Body of chapter one.', layout_type='paragraph', page_number=1),
                   title('chart', 'Most Americans rate K-12 STEM education as average'),
                   dict(chunk_id='b2', text='Chart note.', layout_type='paragraph', page_number=1),
                   title('c2', '2. Most Americans believe STEM jobs pay better', 2)]
        tree = build_document_structure(records, 'doc')
        parent = {n['title']: next(p['title'] for p in tree['nodes'] if p['id'] == n['parent_id']) for n in tree['nodes'] if n['parent_id']}
        self.assertEqual(parent['Most Americans rate K-12 STEM education as average'], '1. Diversity in the STEM workforce')
        self.assertEqual(parent['2. Most Americans believe STEM jobs pay better'], 'Women and Men in STEM')


class PartSpanTests(SimpleTestCase):
    """FINDINGS §41h: GLiNER2 reads "Figure 1 parts 2 & 3" as figures 1 and 3; its part/panel spans drop the parts."""
    def read(self, mention, numbers, items, parts):
        from extraction.services.gliner_entity_service import REFERENCE_PART_LABELS
        text = 'Considering ' + mention + ', we see gain.'
        def entities(t, labels, **kwargs):
            if labels == REFERENCE_PART_LABELS:
                return {'entities': {labels[0]: [dict(text=x, start=mention.index(x), end=mention.index(x) + len(x)) for x in items],
                                     labels[1]: [dict(text=x, start=mention.index(x), end=mention.index(x) + len(x)) for x in parts]}}
            return {'entities': {'reference to a figure': [dict(text=mention, start=12, end=12 + len(mention), confidence=.9)]}}
        model = Mock()
        model.extract_entities.side_effect = entities
        model.extract_json.return_value = {'identifier': [dict(kind='figure', number=n) for n in numbers]}
        return infer_reference_entities([dict(id='b', text=text)], model)['spans'][0]['identifiers']

    def test_numbers_inside_a_part_span_are_dropped(self):
        self.assertEqual(self.read('Figure 1 parts 2 & 3', ['1', '3'], ['1', '2', '3'], ['parts 2 & 3']), [['figure', '1']])

    def test_several_figures_are_kept(self):
        self.assertEqual(self.read('Figs. 1 and 2', ['1', '2'], ['1', '2'], []), [['figure', '1'], ['figure', '2']])

    def test_the_first_number_stays_when_every_item_is_a_part(self):
        self.assertEqual(self.read('Figure 1.a and Figure 1.b', ['1', '1'], [], ['Figure 1.a', 'Figure 1.b']), [['figure', '1']])


class UnnumberedTargetTests(SimpleTestCase):
    def test_a_numberless_reference_reaches_an_unnumbered_table_as_uncertain(self):
        # MMLB-07: "The following table shows the unweighted sample sizes" in a report that numbers no table.
        blocks = [dict(id='p', text='The following table shows the unweighted sample sizes.', layout='paragraph'),
                  dict(id='t', text='Group\tUnweighted sample size\tPlus or minus', layout='table'),
                  dict(id='q', text='Sample sizes and sampling errors for other subgroups are available.', layout='paragraph')]
        spans = [span('p', 14, 'table', 'table', None, direction='earlier')]   # GLiNER2 read only "table" and "earlier"
        links, _ = link_reference_entities(blocks, spans, embed=embed)
        self.assertEqual([(l['from_id'], l['to_id'], l['link_method']) for l in links], [('p', 't', 'described_similarity')])
