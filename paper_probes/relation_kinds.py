"""Count every relation kind stored for the latest completed run of each document (structure tree, references,
related passages, entities, visual graph) and print a few related-passage links to judge by hand.
Usage (from MultiModelAndExtract): $PY -X utf8 ../paper_journal/probes/relation_kinds.py MMLB-01 ... [--sample 4]"""
import os, sys, random
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from extraction.models import LayoutExtractionRun
args = sys.argv[1:]; sample = int(args[args.index('--sample') + 1]) if '--sample' in args else 4
for code in [a for a in args if a.startswith(('MMLB', 'EVAL'))]:
    run = LayoutExtractionRun.objects.filter(version__contract__contract_code=code, status='COMPLETED').order_by('-id').first()
    if not run:
        print(f'== {code}: no completed run'); continue
    t = run.structure; kg = t.get('knowledge_graph', {}); vg = t.get('visual_graph', {}); rp = t.get('related_passages', {})
    leaves = {l['chunk_id']: l for l in t['leaves']}
    links = rp.get('links') or []
    print(f"== {code} run {run.id}: nodes {len(t['nodes'])} leaves {len(leaves)} | references {len(kg.get('source_relations', []))}"
          f" | related {len(links) if isinstance(links, list) else links} ({rp.get('status')})"
          f" | entities {kg.get('entities')} relations {kg.get('relations')} kg={kg.get('status')}"
          f" | visual images {vg.get('images')} objects {vg.get('objects')} rel {vg.get('relations')} text_links {vg.get('text_links')} vg={vg.get('status')}")
    if isinstance(links, list) and links:
        if code == args[0] or '--show' in args:
            print('   link keys:', sorted(links[0]))
        for link in random.Random(code).sample(links, min(sample, len(links))):
            a, b = leaves.get(link.get('from_id') or link.get('source_id')), leaves.get(link.get('to_id') or link.get('target_id'))
            if a and b:
                print(f"   p{a.get('page_number')} {a['text'][:110]!r}\n     ~ p{b.get('page_number')} {b['text'][:110]!r}")
