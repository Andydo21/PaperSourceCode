"""Shared protocol utilities for EXP.docx experiments E5, E6, E7, and E9.

Provides:
- Exact 20-field JSONL record schema required by EXP.docx Section VI
- Offline Qwen tokenizer counter (falls back to whitespace heuristic only if missing)
- 95% bootstrap confidence intervals, exact two-sided McNemar test, and Cohen's kappa
- Git commit & snapshot fingerprinting
"""
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import random
import subprocess
import warnings

ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = ROOT / 'research_evaluation_20261030'
DEFAULT_TOKENIZER = os.getenv(
    'QWEN_TOKENIZER_JSON',
    str(ROOT.parent / 'Contract_DL' / 'runtime' / 'models' / 'qwen-tokenizer' / 'tokenizer.json'),
)

REQUIRED_LOG_FIELDS = (
    'experiment_id',
    'config_id',
    'question_id',
    'document_id',
    'corpus_snapshot',
    'graph_snapshot',
    'git_commit',
    'model_id',
    'model_revision',
    'seed',
    'evidence_ids',
    'prompt_tokens',
    'output_tokens',
    'raw_answer',
    'final_answer',
    'citations',
    'latency_ms',
    'gold_answer',
    'grade',
    'error_type',
)

_TOKENIZER = None


def get_git_commit(repo_dir=ROOT):
    try:
        out = subprocess.check_output(
            ['git', '-C', str(repo_dir), 'rev-parse', '--short', 'HEAD'],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or 'unknown'
    except Exception:
        return 'unknown'


def file_sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for chunk in iter(lambda: handle.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def _load_tokenizer():
    global _TOKENIZER
    if _TOKENIZER is None:
        from tokenizers import Tokenizer
        _TOKENIZER = Tokenizer.from_file(DEFAULT_TOKENIZER)
    return _TOKENIZER


def count_text_tokens(text):
    """Exact token count using local Qwen tokenizer JSON (or char/4 fallback if library absent)."""
    if not text:
        return 0
    try:
        return len(_load_tokenizer().encode(text, add_special_tokens=False).ids)
    except ImportError:
        # The fallback changes token budgets and therefore which sources get selected: never mix it with exact runs.
        warnings.warn('tokenizers not installed: using char/4 token estimate, results are not comparable', stacklevel=2)
        return max(1, len(text) // 4)


def count_chat_tokens(messages):
    """Exact prompt token count over a chat message list (role + content + small chatml overhead)."""
    total = 0
    for msg in messages:
        content = msg.get('content', '')
        if isinstance(content, list):
            text = '\n'.join(
                part.get('text', '') for part in content if isinstance(part, dict) and part.get('type') == 'text'
            )
        else:
            text = str(content or '')
        total += 4 + count_text_tokens(text)
    return total + 3


def make_log_record(**kwargs):
    """Build a Section-VI-compliant record containing all 20 required fields."""
    record = {field: kwargs.get(field) for field in REQUIRED_LOG_FIELDS}
    for key, value in kwargs.items():
        if key not in record:
            record[key] = value
    return record


def validate_log_record(record):
    missing = [f for f in REQUIRED_LOG_FIELDS if f not in record]
    if missing:
        raise ValueError(f'Log record missing required fields: {missing}')
    return record


def bootstrap_ci(values, n_boot=2000, seed=20261127, alpha=0.05):
    """Non-parametric percentile bootstrap 95% CI for a mean/proportion."""
    vals = [float(v) for v in values if v is not None]
    n = len(vals)
    if n == 0:
        return dict(mean=None, low=None, high=None, n=0)
    mean = sum(vals) / n
    if n == 1:
        return dict(mean=mean, low=mean, high=mean, n=1)
    rng = random.Random(seed)
    boots = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    lo = boots[max(0, int((alpha / 2) * n_boot))]
    hi = boots[min(n_boot - 1, int((1 - alpha / 2) * n_boot))]
    return dict(mean=mean, low=lo, high=hi, n=n)


def exact_mcnemar(a_ok, b_ok):
    """Exact two-sided McNemar test on paired binary outcomes (1/True vs 0/False)."""
    if len(a_ok) != len(b_ok):
        raise ValueError('Paired vectors must have equal length')
    b_wins = sum(1 for a, b in zip(a_ok, b_ok) if not a and b)
    a_wins = sum(1 for a, b in zip(a_ok, b_ok) if a and not b)
    n = a_wins + b_wins
    if n == 0:
        return dict(a_only=0, b_only=0, discordant=0, p_value=1.0)
    k = min(a_wins, b_wins)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    p = min(1.0, 2.0 * tail)
    return dict(a_only=a_wins, b_only=b_wins, discordant=n, p_value=p)


def paired_sign_test(a_vals, b_vals, eps=1e-9):
    """Exact two-sided paired sign test for continuous/ordinal per-question scores."""
    if len(a_vals) != len(b_vals):
        raise ValueError('Paired vectors must have equal length')
    a_better = sum(1 for a, b in zip(a_vals, b_vals) if (a - b) > eps)
    b_better = sum(1 for a, b in zip(a_vals, b_vals) if (b - a) > eps)
    ties = len(a_vals) - a_better - b_better
    n = a_better + b_better
    if n == 0:
        return dict(wins=0, losses=0, ties=ties, p_value=1.0)
    k = min(a_better, b_better)
    p = min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))
    return dict(wins=a_better, losses=b_better, ties=ties, p_value=p)


def cohen_kappa(labels_a, labels_b):
    """Unweighted Cohen's kappa between two categorical label sequences."""
    if len(labels_a) != len(labels_b):
        raise ValueError('Annotator label sequences must have equal length')
    n = len(labels_a)
    if n == 0:
        return None
    observed = sum(1 for a, b in zip(labels_a, labels_b) if a == b) / n
    ca, cb = Counter(labels_a), Counter(labels_b)
    categories = set(ca) | set(cb)
    expected = sum((ca[c] / n) * (cb[c] / n) for c in categories)
    if abs(1.0 - expected) < 1e-12:
        return 1.0 if abs(1.0 - observed) < 1e-12 else 0.0
    return (observed - expected) / (1.0 - expected)
