"""Probe: NLI (nli-deberta-v3-xsmall) on the cases of probe_reference_use.py. Runtime Python, CPU."""
import sys
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer
sys.path.insert(0, 'scratch')
from probe_reference_use import CASES  # noqa: E402
path = 'scratch/a3-models/nli-deberta-v3-xsmall'
tok, net = AutoTokenizer.from_pretrained(path), AutoModelForSequenceClassification.from_pretrained(path).eval()
right = 0
for sentence, expression, expected in CASES:
    hyp = f'"{expression}" refers to a table, figure, section or step elsewhere in this document.'
    with torch.inference_mode():
        p = net(**tok(sentence, hyp, return_tensors='pt')).logits.softmax(-1)[0].tolist()
    ent = p[1]
    said = ent > max(p[0], p[2])
    right += said == expected
    print(f"{'ok ' if said == expected else 'BAD'} c={p[0]:.2f} e={p[1]:.2f} n={p[2]:.2f} {expression!r}")
print(f'{right}/{len(CASES)}')
