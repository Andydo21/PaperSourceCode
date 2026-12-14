import unittest

from evaluation.ablation_adapters import render
from evaluation.strata import label

TABLE = dict(columns=['Term', '', 'Specifications'],
             rows=[['Motion angle and stroke', 'J1', '±130°'], ['', 'J2', '±146.6°'], ['Maximum payload', '', '3kg']])


def node(eid, table=None, cells=None):
    return dict(evidence_id=eid, text='robot spec', table=table, breadcrumb=['Spec'],
                production_source=dict(structure_metadata=dict(table_cells=cells or [])))


class StrongFlatTests(unittest.TestCase):
    def test_cells_carry_their_header_and_row_group(self):
        text = render([node('T', TABLE)], 'H')
        self.assertIn('Term: Motion angle and stroke; J2; Specifications: ±146.6°', text)
        self.assertIn('Term: Maximum payload; Specifications: 3kg', text)
        self.assertTrue(text.startswith('[T]\n'))  # same prefix as A, no breadcrumb
        self.assertEqual(render([node('T', TABLE)], 'A').split('\n')[0], text.split('\n')[0])


class FilledPodsTests(unittest.TestCase):
    def test_row_group_label_fills_the_rows_it_spans_and_nothing_else(self):
        from evaluation.ablation_adapters import fill_merged_rows
        spans = '{"table_header_rows":[1],"merged_cells":[{"row":1,"column":1,"rowspan":1,"colspan":2},' \
                '{"row":2,"column":1,"rowspan":2,"colspan":1}]}'
        rendered = '\n\n'.join(['### [T]', spans, '| Term |  | Specifications |', '| --- | --- | --- |',
                                '| Motion angle and stroke | J1 | ±130° |', '|  | J2 | ±146.6° |',
                                '|  | Maximum payload | 3kg |', 'Next source text'])
        out = fill_merged_rows(rendered).split('\n\n')
        self.assertEqual(out[5], '| Motion angle and stroke | J2 | ±146.6° |')
        self.assertEqual(out[6], '|  | Maximum payload | 3kg |')  # outside the rowspan
        self.assertEqual(out[2], '| Term |  | Specifications |')  # a colspan is not copied sideways
        self.assertEqual([out[i] for i in (0, 1, 3, 4, 7)], [rendered.split('\n\n')[i] for i in (0, 1, 3, 4, 7)])
        self.assertEqual(fill_merged_rows('| a |  |\n\nplain'), '| a |  |\n\nplain')  # no metadata, no change


class StrataTests(unittest.TestCase):
    def test_text_simple_and_hierarchical_tables(self):
        span = [dict(row=1, column=1, header=True), dict(row=2, column=1, header=False, rowspan=2)]
        nodes = dict(t=node('t'), s=node('s', TABLE, [dict(row=1, column=1, header=True)]), h=node('h', TABLE, span))
        question = lambda gold, cats=(): dict(question_id='Q', gold_evidence_ids=gold, categories=list(cats))
        self.assertEqual(label(question(['t']), nodes)['stratum'], 'G1')
        self.assertEqual(label(question(['s'], ['footnote']), nodes), dict(stratum='G2', flags=['condition'],
                                                                           reason='table without spans'))
        hierarchical = label(question(['h', 't']), nodes)
        self.assertEqual((hierarchical['stratum'], hierarchical['flags']), ('G3', ['multi_source']))
        self.assertIn('rowspan=2', hierarchical['reason'])


if __name__ == '__main__':
    unittest.main()
