"""Probe: can GLiNER2 classification tell a numberless expression that points to a part of the document ("the
following table") from an ordinary use of the word ("the PostgreSQL heartbeat table")? Expected labels are from the
manual review of the 201 evaluation documents plus manual-style positives. Run with the runtime Python:
D:/Django_project/Contract_DL/Contract_DL/runtime/windows-env/Scripts/python.exe -X utf8 scratch/probe_reference_use.py"""
from gliner2 import GLiNER2

CASES = [  # (sentence, marked expression, points to the document?)
    ('2025a] to the quantization index tables', 'quantization index tables', False),
    ('Outcomes are some slight changes in the ranges in the decision table, but no change in the conclusion.', 'decision table', True),
    ('This estimator family extends the Bayesian shrinkage framework to a multi-site setting where no party inspects the pooled table.', 'pooled table', False),
    ('AI assistance was used for figure formatting and proofreading.', 'figure', False),
    ('For each method, the digital portrait is used as the reference.', 'digital portrait', False),
    ('Si può far stampare su un foglio bianco una tabella di Word, che va benissimo allo scopo.', 'tabella di Word', False),
    ('Campionando nello stesso video della durata di 21 secondi altre serie di tempi di contatto si ottiene la tabella precedente.', 'tabella precedente', True),
    ('The following table presents a numerical comparison of the total cost values obtained using three different control strategies.', 'table', True),
    ('These subtasks, along with their execution metadata, are persisted in the PostgreSQL metadata store.', 'PostgreSQL metadata store', False),
    ('Executors send regular heartbeats to the Minion Server, which persists them into the PostgreSQL DB heartbeat table.', 'PostgreSQL DB heartbeat table', False),
    ('Re-check the gap after the previous step.', 'the previous step', True),
    ('Tighten the screws to the torque given in the table below.', 'the table below', True),
    ('As the figure above shows, the error falls with the sample size.', 'the figure above', True),
    ('The results of the previous section confirm the bound.', 'the previous section', True),
    ('Each row of the lookup table stores one code word.', 'lookup table', False),
    ('The authors thank the reviewers for help with the figures.', 'figures', False),
    ('Nhiệt độ vận hành được liệt kê trong bảng dưới đây.', 'bảng dưới đây', True),
    ('Dữ liệu được ghi vào bảng nhật ký của cơ sở dữ liệu.', 'bảng nhật ký', False),
]
LABELS = {
    'document_part': 'The marked expression directs the reader to a table, figure, section, step or passage of this same document.',
    'ordinary_use': 'The marked expression only names an ordinary thing or activity (such as a database table, a portrait, formatting work); it does not direct the reader to a part of this document.',
}
if __name__ == '__main__':
    model = GLiNER2    .from_pretrained('scratch/a3-models/gliner2-multi-v1', map_location='cpu', local_files_only=True).eval()
    tasks = {'reference_use': dict(labels=LABELS, multi_label=False, class_act='softmax', cls_threshold=0., top_k=2)}
    right = 0
    for sentence, expression, expected in CASES:
        text = f'Marked expression: "{expression}"\n\nSentence: {sentence}'
        out = model.classify_text(text, tasks, include_confidence=True)['reference_use']
        scores = {d['label']: d['confidence'] for d in (out if isinstance(out, list) else [out])}
        said = scores.get('document_part', 0) > scores.get('ordinary_use', 0)
        right += said == expected
        print(f"{'ok ' if said == expected else 'BAD'} doc={scores.get('document_part', 0):.2f} {expression!r}")
    print(f'{right}/{len(CASES)}')
