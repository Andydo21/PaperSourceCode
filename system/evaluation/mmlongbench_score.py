"""Official MMLongBench-Doc scoring (eval/eval_score.py of github.com/mayubo2333/MMLongBench-Doc, Apache-2.0),
ported unchanged except: list strings are parsed with ast.literal_eval instead of eval (the predictions are model
output), debug prints are removed, and the no-op `s.rstrip(...)` lines without assignment are kept as no-ops so that
scores match the official implementation."""
import ast
import re
from math import isclose


def levenshtein_distance(s1, s2):
    if len(s1) > len(s2):
        s1, s2 = s2, s1
    distances = range(len(s1) + 1)
    for i2, c2 in enumerate(s2):
        distances_ = [i2 + 1]
        for i1, c1 in enumerate(s1):
            if c1 == c2:
                distances_.append(distances[i1])
            else:
                distances_.append(1 + min((distances[i1], distances[i1 + 1], distances_[-1])))
        distances = distances_
    return distances[-1]


def anls_compute(groundtruth, prediction, threshold=0.5):
    dist = levenshtein_distance(groundtruth, prediction)
    length = max(len(groundtruth.upper()), len(prediction.upper()))
    value = 0.0 if length == 0 else float(dist) / float(length)
    anls = 1.0 - value
    return 0.0 if anls <= threshold else anls


def is_float_equal(reference, prediction, include_percentage=False, is_close=False):
    def get_precision(gt_ans):
        return len(str(gt_ans).split('.')[-1]) if '.' in str(gt_ans) else 3
    reference = float(str(reference).strip().rstrip('%').strip())
    try:
        prediction = float(str(prediction).strip().rstrip('%').strip())
    except Exception:
        return False
    for item in ([reference / 100, reference, reference * 100] if include_percentage else [reference]):
        try:
            if is_close and isclose(item, prediction, rel_tol=0.01):
                return True
            precision = max(min(get_precision(prediction), get_precision(item)), 2)
            if round(prediction, precision) == round(item, precision):
                return True
        except Exception:
            continue
    return False


def get_clean_string(s):
    s = str(s).lower().strip()
    s = re.sub(r'\s*\([^)]*\)', '', s).strip()  # official code: unit suffix stripping above this line has no effect
    s = re.sub(r"^['\"]|['\"]$", '', s).strip()
    s = s.strip().lstrip('$').strip()
    return s.strip().rstrip('%').strip()


def is_exact_match(s):
    return bool('https://' in s or s.endswith('.py') or s.endswith('ipynb') or s.startswith('page')
                or re.fullmatch(r'\b\d+(-\d+|\s\d+)?\b', s) or 'a.m.' in s or 'p.m.' in s
                or re.fullmatch(r'\b\d{4}[-\s]\d{2}[-\s]\d{2}\b', s) or re.fullmatch(r'\b\d{4}[-\s]\d{2}\b', s)
                or re.fullmatch(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', s))


def isfloat(num):
    try:
        float(num)
        return True
    except ValueError:
        return False


def as_list(value):
    if isinstance(value, str) and value.startswith('['):
        try:
            value = ast.literal_eval(value)
        except (ValueError, SyntaxError):
            pass
    return value if isinstance(value, list) else [value]


def eval_score(gt, pred, answer_type):
    if answer_type == 'Int':
        try:
            gt, pred = int(gt), int(float(pred))
        except Exception:
            pred = ''
        return float(gt == pred)
    if answer_type == 'Float':
        try:
            gt = float(get_clean_string(str(gt)))
            pred = float(get_clean_string(str(pred)))
        except Exception:
            pred = ''
        return float(is_float_equal(gt, pred, include_percentage=True, is_close=True))
    if answer_type in ('Str', 'None'):
        gt, pred = get_clean_string(gt), get_clean_string(pred)
        return float(gt == pred) if is_exact_match(gt) else anls_compute(gt, pred)
    gt, pred = as_list(gt), as_list(pred)
    if len(gt) != len(pred):
        return 0.0
    gt = sorted(get_clean_string(a) for a in gt)
    pred = sorted(get_clean_string(a) for a in pred)
    if isfloat(gt[0]) or is_exact_match(gt[0]):
        return float('-'.join(gt) == '-'.join(pred))
    return min(anls_compute(g, p) for g, p in zip(gt, pred))


def eval_acc_and_f1(samples):
    scored = [s for s in samples if 'score' in s]
    if not scored:
        return 0.0, 0.0
    acc = sum(s['score'] for s in scored) / len(scored)
    answerable = [s for s in scored if s['answer'] != 'Not answerable']
    predicted = [s for s in scored if s['pred'] != 'Not answerable']
    recall = sum(s['score'] for s in answerable) / len(answerable) if answerable else 0.0
    precision = sum(s['score'] for s in answerable) / len(predicted) if predicted else 0.0
    f1 = 2 * recall * precision / (recall + precision) if recall + precision > 0 else 0.0
    return acc, f1


if __name__ == '__main__':  # self-check against hand-computed cases of the official rules
    assert eval_score('8', '8.0', 'Int') == 1.0 and eval_score('8', 'eight', 'Int') == 0.0
    assert eval_score('12.5', '12.5%', 'Float') == 1.0 and eval_score('0.125', '12.5', 'Float') == 1.0
    assert eval_score('Not answerable', 'not answerable', 'None') == 1.0
    assert eval_score("['a', 'b']", "['b', 'a']", 'List') == 1.0 and eval_score("['1', '2']", "['1']", 'List') == 0.0
    assert eval_acc_and_f1([dict(score=1.0, answer='x', pred='x'), dict(score=0.0, answer='Not answerable', pred='y')]) == (0.5, 2/3)
    print('ok')
