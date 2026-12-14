"""Component ablation of the production flow on the pilot questions: the full system and one component removed at a
time, answer level, text-only generator input. Production code is unchanged; each arm patches one function or
setting for its own calls only, and arms run one after another (the generator gateway serves one request at a time).

  full        the deployed flow
  no_graph    A3_GRAPH_ENABLED=False: seeds only, no graph expansion
  no_refs     graph expansion without REFERENCES neighbors (numbered and numberless)
  no_plan     the original question as the only retrieval query (no query plan)
  no_grid     the full arm's retrieval; pods show tables as their OCR text instead of a grid (generation only)

ColPali is not an arm: the 201-document index was built without it (COLPALI_BASE_URL unset), so every arm has no
ColPali channel. Run from MultiModelAndExtract after `. scratch/host.env.sh`, runtime and generator up:
  $PY -X utf8 -m evaluation.runners.pilot_components FROZEN OUT [--arms full,no_graph] [--questions P001,P002]
Writes OUT/answers_<arm>.jsonl (one row per question, same fields as pilot_mainflow) and resumes from them."""
import argparse
import copy
import json
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

from . import pilot_mainflow as mainflow  # sets up Django and the generation hooks
from django.contrib.auth import get_user_model
from django.test import override_settings
from extraction.services import document_graph_service
from question_answering.services import knowledge_answer_service, knowledge_search_service

ARMS = ('full', 'no_graph', 'no_refs', 'no_plan', 'no_grid')
RETRIEVAL_OF = {'no_grid': 'full'}  # arms that only change generation reuse another arm's retrieval
REFERENCE_REASONS = {'document_reference', 'described_reference'}
original_neighbors = document_graph_service.repository.neighbors
original_pods = knowledge_answer_service.answer_source_pods


def neighbors_without_references(*args, **kwargs):
    return [row for row in original_neighbors(*args, **kwargs) if row.get('reason') not in REFERENCE_REASONS]


def pods_without_grid(sources, graph, *args, **kwargs):
    """Drop the validated cell grid so the pod keeps the table's OCR text, as for an unresolved table."""
    stripped = []
    for source in sources:
        metadata = source.get('structure_metadata') or {}
        if 'table_rows' in metadata:
            source = copy.copy(source)
            source['structure_metadata'] = {k: v for k, v in metadata.items() if k != 'table_rows'}
        stripped.append(source)
    return original_pods(stripped, graph, *args, **kwargs)


@contextmanager
def arm(name):
    with ExitStack() as stack:
        if name == 'no_graph':
            stack.enter_context(override_settings(A3_GRAPH_ENABLED=False))
        elif name == 'no_refs':
            stack.enter_context(patch.object(document_graph_service.repository, 'neighbors', neighbors_without_references))
        elif name == 'no_plan':
            stack.enter_context(patch.object(knowledge_search_service, 'plan_retrieval_questions',
                                              lambda query: dict(status='disabled', queries=[query])))
        elif name == 'no_grid':
            stack.enter_context(patch.object(knowledge_answer_service, 'answer_source_pods', pods_without_grid))
        elif name != 'full':
            raise ValueError('Unknown arm '+name)
        yield


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('frozen')
    parser.add_argument('out')
    parser.add_argument('--arms', default=','.join(ARMS))
    parser.add_argument('--questions', default='')
    args = parser.parse_args()
    arms = args.arms.split(',')
    if set(arms) - set(ARMS):
        raise SystemExit('Unknown arm')
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    targets = {a: out/f'answers_{a}.jsonl' for a in arms}
    done = {a: {r['question_id'] for r in map(json.loads, t.open(encoding='utf-8')) if r['status'] == 'completed'
                and r['generation_status'] != 'retrieval_unavailable'
                and (r.get('generation_diagnostics') or {}).get('state') != 'gateway_unavailable'}
            if t.exists() else set() for a, t in targets.items()}
    questions = [json.loads(l) for l in (Path(args.frozen)/'gold_questions.jsonl').open(encoding='utf-8')]
    if args.questions:
        questions = [q for q in questions if q['question_id'] in args.questions.split(',')]
    user = get_user_model().objects.get(pk=mainflow.USER_ID)
    for question in questions:
        retrievals = {}
        for name in arms:
            if question['question_id'] in done[name]:
                continue
            source = RETRIEVAL_OF.get(name, name)
            if source not in retrievals:
                with arm(source):
                    retrievals[source] = mainflow.retrieve(user, question)
            with arm(name):
                row = mainflow.generate(question, retrievals[source], 'off')
            row.update(arm=name, retrieval_arm=source)
            with targets[name].open('a', encoding='utf-8') as stream:
                stream.write(json.dumps(row, ensure_ascii=False, default=str)+'\n')
            print(question['question_id'], name, row['status'], row['generation_status'],
                  round(row['retrieval_ms']/1000), round(row['generation_ms']/1000), len(row['sources']), flush=True)


if __name__ == '__main__':
    main()
