"""Source-text eligibility, GLiNER2 structure review and document reference relations."""
import re
from extraction import STRUCTURE_REVIEW_SCHEMA


def source_layout_excluded(leaf):
    """Page headers/footers: kept as embedding sources, left out of reference linking."""
    from .document_structure_service import normalize_layout
    return normalize_layout(leaf.get('layout_type')) in {'page_header','page_footer'}


def source_text_eligible(leaf):
    """Select real source text by provenance, never by its words or name shape."""
    meta=leaf.get('structure_metadata') or {}
    return (bool(leaf.get('text','').strip())
        and meta.get('ocr_status') not in {'skipped','failed','rejected','empty','unresolved'}
        and meta.get('text_source')!='visual_display_label'
        and not meta.get('display_only')
        and meta.get('visual_ocr_status')!='failed')


def source_retrieval_eligible(leaf):
    """Page furniture stays searchable, including older trees with its legacy exclusion flag."""
    return source_text_eligible(leaf) and (not leaf.get('retrieval_excluded') or source_layout_excluded(leaf))

def _request_runtime(route,payload,timeout=600,*,expected_model):
    import requests
    from django.conf import settings
    from .contract_pipeline_service import NGROK_HEADERS
    response=requests.post(settings.RAG_INFERENCE_URL.rstrip('/')+'/rag/'+route,
                           json=payload,headers=NGROK_HEADERS,timeout=timeout)
    response.raise_for_status();result=response.json()
    if result.get('model')!=expected_model:raise ValueError('Invalid GLiNER runtime model')
    return result


def structure_review_policy():
    from .gliner_identity_classifier import MODEL_ID as classifier_model,REVISION
    return dict(model=classifier_model,revision=REVISION,schema=STRUCTURE_REVIEW_SCHEMA,
        representation='direct_source_pair_classification_with_direction_check',
        acceptance_threshold=.9,margin=.1,source_character_limit=1800,
        classification_max_words=4096,
        classification_labels={kind:structure_pair_labels(kind) for kind in ('NEXT','CONTAINS')})


def structure_pair_labels(kind):
    relation=('Source A should be read before Source B in the document reading flow'
              if kind=='NEXT' else 'Source B belongs under the section or content scope of Source A')
    return dict(supported=relation+'. The quoted source contents support this proposed relation.',
        disputed='The quoted source contents contradict the proposed relation: '+relation+'.',
        uncertain='The quoted contents do not establish whether this proposed relation is correct. '
            'Related entities, matching words or presentation order alone do not establish document reading order or containment.')


def infer_structure_pairs(pairs,predictor=None):
    """Classify known Surya source pairs independently of entity detection."""
    from .gliner_identity_classifier import read_scores,run_with_classifier
    if (not isinstance(pairs,list) or len(pairs)>16 or any(not isinstance(p,dict)
            or not isinstance(p.get('id'),str) or p.get('kind') not in {'NEXT','CONTAINS'}
            or any(not isinstance(p.get(side),str) or not p[side].strip() or len(p[side])>1800
                   for side in ('left','right')) for p in pairs)
            or len({p['id'] for p in pairs})!=len(pairs)):
        raise ValueError('Invalid structure review batch')
    policy=structure_review_policy()
    def classify_all(model):
        decisions=[]
        for pair in pairs:
            labels=policy['classification_labels'][pair['kind']]
            tasks={'source_relation':dict(labels=labels,multi_label=True,class_act='softmax',cls_threshold=0.,top_k=3)}
            inputs=[];raw=[]
            for swapped in (False,True):
                # Swapped endpoints are a direction-sensitivity probe, not gold.
                sources=dict(left=pair['right'],right=pair['left']) if swapped else pair
                for sides in (('left','right'),('right','left')):
                    # Within each probe, A/B remain fixed across presentations.
                    text='Proposed source relation: '+pair['kind']+'(A, B)\n\n'+'\n\n'.join(
                        ('Source A quotation: ' if side=='left' else 'Source B quotation: ')+sources[side] for side in sides)
                    inputs.append(text)
                    raw.append(model.classify_text(text,tasks,include_confidence=True,
                        max_len=policy['classification_max_words']))
            scores=[read_scores(r,task='source_relation',labels=labels) for r in raw]
            winners=[max(s,key=s.get) for s in scores]
            status='unresolved';reason='below_acceptance_threshold'
            if winners[0]!=winners[1] or winners[2]!=winners[3]:reason='presentation_disagreement'
            elif winners[0]=='uncertain':reason='model_uncertain'
            elif winners[2]!={'supported':'disputed','disputed':'supported'}[winners[0]]:
                reason='relation_direction_not_distinguished'
            elif all(s[label]>=policy['acceptance_threshold'] and
                    s[label]-max(v for k,v in s.items() if k!=label)>=policy['margin'] for s,label in zip(scores,winners)):
                status=winners[0];reason='accepted_direct_pair_classification'
            decisions.append(dict(id=pair['id'],status=status,reason=reason,
                supported=min(s['supported'] for s in scores[:2]),reverse=min(s['disputed'] for s in scores[:2]),
                scores_forward=scores[0],scores_reverse=scores[1],raw_outputs=raw,
                scores_swapped_endpoints=scores[2:],
                direction_check='model_consistency_probe_not_ground_truth',
                model_inputs=inputs,proposed_relation=pair['kind'],
                evidence=[dict(source='left',quote=pair['left']),dict(source='right',quote=pair['right'])],
                diagnostics_scope='direct_pair_classification_scores_not_verified_structure'))
        return dict(model=policy['model'],revision=policy['revision'],schema=STRUCTURE_REVIEW_SCHEMA,
            decisions=decisions,inference_policy=policy,policy='model_proposal_not_verified_structure')
    return run_with_classifier(classify_all,predictor) if pairs else classify_all(predictor)


def request_structure_pairs(pairs):
    policy=structure_review_policy()
    result=_request_runtime('gliner_structure',dict(pairs=pairs),expected_model=policy['model'])
    if (result.get('schema')!=STRUCTURE_REVIEW_SCHEMA
            or result.get('model')!=policy['model'] or result.get('revision')!=policy['revision']
            or result.get('inference_policy')!=policy or len(result['decisions'])!=len(pairs)
            or {r['id'] for r in result['decisions']}!={p['id'] for p in pairs}):
        raise ValueError('Invalid structure review response')
    return result


REFERENCE_SCHEMA='gliner2-identified-entities-linked-v7'
# Inside a mention read as several numbers: an item's number vs the label of a part or panel of one item.
REFERENCE_PART_LABELS=['number of a table, figure, equation or section','label of a part or panel inside a figure or table']
# GLiNER2 identifies two kinds of entity: reference expressions ("Figure 3", "Table II", "the previous step", "(*2)") and
# the label each item declares ("FIG. 3.", "Step 2:", "(8)" closing an equation, "*2 :" opening a footnote line).
# A separate step links them.
REFERENCE_MENTION_LABELS=['reference to a table','reference to a figure','reference to an equation or section',
    'reference to a footnote','reference to an earlier step, instruction or passage']
REFERENCE_MENTION_THRESHOLD=.4
# Added for caption/table/figure blocks: with "reference to …" labels alone the model often skips a caption's own label
# ("Bảng 2:", "Tableau 2 :", "Table 1:"); probe paper_journal/probes/ref_self_label_probe.py, FINDINGS §21.
# Spans found by these are only ever a block's own label, never a reference, and take their kind from the label
# (v4 used them as references too: "Decision table" inside a caption, "VS087", "4,513" → 7 wrong edges, FINDINGS §23).
REFERENCE_SELF_LABELS=['table number','figure number']
SELF_LABEL_LAYOUTS={'figure_caption','caption','table','figure'}
# Surya layout types an unnumbered reference of each kind can point to.
KIND_LAYOUTS={'table':{'table'},'figure':{'figure','figure_caption'},'section':{'title'},'footnote':{'footnote'}}
REFERENCE_IDENTIFIER_SCHEMA={'identifier':[
    'kind::[table|figure|equation|section|step|footnote|clause|reference]::str::what kind of item the label names',
    'number::str::the number or code of the item, e.g. 3, 3a, IV, 5.2.3, (4), [12], *1']}
REFERENCE_DIRECTIONS={'earlier':'points back to something stated before it',
                      'later':'points ahead to something that follows'}
# Blocks whose first identified item is their own label (it may follow sub-panel marks such as "(a) (b)").
LABELLED_LAYOUTS={'figure_caption','caption','table','figure','footnote','formula','equation'}
# Items that label any block they open: "Step 2:", "3.1", "Điều 5".
SELF_LABEL_KINDS={'step','section','clause'}
# Described references ("the decision table") go to the most similar candidate; candidates this close to the best
# count as a tie and the nearest wins, so a bare "the previous step" still means the one just before.
REFERENCE_DESCRIPTION_MARGIN=.03


def reference_policy():
    from .gliner_identity_classifier import MODEL_ID as model,REVISION
    return dict(model=model,revision=REVISION,schema=REFERENCE_SCHEMA,mention_labels=REFERENCE_MENTION_LABELS,
        mention_threshold=REFERENCE_MENTION_THRESHOLD,self_labels=REFERENCE_SELF_LABELS,identifier_schema=REFERENCE_IDENTIFIER_SCHEMA,
        directions=REFERENCE_DIRECTIONS,part_labels=REFERENCE_PART_LABELS,
        linking='same_kind_and_number_else_bge_m3_closest_same_kind_in_reading_direction',
        description_margin=REFERENCE_DESCRIPTION_MARGIN)


CJK_CHARACTER=re.compile(r'[぀-ヿ㐀-䶿一-鿿豈-﫿가-힯]')


def cjk_aware_splitter(default):
    """GLiNER2's default word splitter makes unspaced CJK text ("表2および図3に示す") one word, so no span is found in it.
    This one gives every CJK character its own word and leaves other text as `default` splits it; GLiNER2's built-in
    "char" splitter would also break Latin-script words with diacritics ("Bảng"). Probe: ref_cjk_window_probe.py."""
    def split(text,lower=True):
        for token,start,end in default(text,lower):
            if not CJK_CHARACTER.search(token):
                yield token,start,end;continue
            run=start
            for i in range(start,end):
                if CJK_CHARACTER.match(text[i]):
                    if run<i:yield (text[run:i].lower() if lower else text[run:i]),run,i
                    yield text[i],i,i+1;run=i+1
            if run<end:yield (text[run:end].lower() if lower else text[run:end]),run,end
    return split


def infer_reference_entities(blocks,predictor=None):
    """Runtime: GLiNER2 finds the reference expressions of each block and reads each expression
    as one or more (kind, number); an expression without a number also gets its reading direction. No link here."""
    from .gliner_identity_classifier import run_with_classifier
    if (not isinstance(blocks,list) or any(not isinstance(b,dict) or not isinstance(b.get('id'),str)
            or not isinstance(b.get('text'),str) for b in blocks) or len({b['id'] for b in blocks})!=len(blocks)):
        raise ValueError('Invalid reference source blocks')
    policy=reference_policy()
    def read_spans(model):
        identities={};spans=[]
        def identify(text):
            """Every (kind, number) GLiNER2 reads in a short span; "tables 5 and 6" gives two, the second inheriting
            the kind of the first."""
            if text not in identities:
                found=[];kind=None
                for row in model.extract_json(text,REFERENCE_IDENTIFIER_SCHEMA,threshold=.3).get('identifier',[]):
                    kind=row.get('kind') or kind
                    number=str(row['number']).strip('()[]*. ').upper() if row.get('number') else ''
                    if number:found.append([kind,number])
                if len(found)>1:
                    # "Figure 1 parts 2 & 3" reads as figures 1 and 3; GLiNER2's own part/panel spans tell which numbers
                    # are parts (FINDINGS §41h); with no part span the reading is kept as it is.
                    entities=model.extract_entities(text,REFERENCE_PART_LABELS,threshold=.3,include_spans=True).get('entities',{})
                    parts=[(e['start'],e['end']) for e in entities.get(REFERENCE_PART_LABELS[1],[])]
                    if parts:
                        items=[set(re.findall(r'[0-9A-Z]+',e['text'].upper())) for e in entities.get(REFERENCE_PART_LABELS[0],[])
                               if not any(a<=e['start'] and e['end']<=b for a,b in parts)]
                        found=[f for f in found if any(f[1] in i for i in items)] or found[:1]
                identities[text]=found or [[kind,None]]
            return identities[text]
        for block in blocks:
            text=block['text'][:2000];seen=set()
            labels=REFERENCE_MENTION_LABELS+(REFERENCE_SELF_LABELS if block.get('layout') in SELF_LABEL_LAYOUTS else [])
            found=model.extract_entities(text,labels,threshold=REFERENCE_MENTION_THRESHOLD,
                                         include_spans=True,include_confidence=True)
            for entity_type,rows in found.get('entities',{}).items():
                role='label' if entity_type in REFERENCE_SELF_LABELS else 'reference'
                for span in rows:
                    key=(span.get('start'),span.get('end'))
                    if key in seen or type(key[0]) is not int or text[key[0]:key[1]]!=span.get('text'):continue
                    seen.add(key);identifiers=identify(span['text'])
                    if role=='label':
                        kind=entity_type.split()[0]
                        identifiers=[[kind,n] for _,n in identifiers if n] or [[kind,None]]
                    item=dict(block_id=block['id'],start=key[0],end=key[1],text=span['text'],
                              kind=identifiers[0][0],number=identifiers[0][1],identifiers=identifiers,
                              confidence=float(span['confidence']),direction=None,role=role)
                    if role=='label':
                        spans.append(item);continue
                    if not item['number']:
                        raw=model.classify_text('Reference: '+span['text']+'\nPassage: '+text[:400],
                            {'direction':dict(labels=REFERENCE_DIRECTIONS,multi_label=True,class_act='softmax',
                                              cls_threshold=0.,top_k=2)},include_confidence=True)
                        votes=raw['direction'] if isinstance(raw['direction'],list) else [raw['direction']]
                        item['direction']=max(votes,key=lambda v:v['confidence'])['label']
                    spans.append(item)
        return dict(model=policy['model'],revision=policy['revision'],schema=REFERENCE_SCHEMA,spans=spans)
    if not blocks:
        return dict(model=policy['model'],revision=policy['revision'],schema=REFERENCE_SCHEMA,spans=[])
    def read_all(model):
        processor=getattr(model,'processor',None);default=getattr(processor,'word_splitter',None)
        if default is None:return read_spans(model)
        processor.word_splitter=cjk_aware_splitter(default)
        try:return read_spans(model)
        finally:processor.word_splitter=default
    return run_with_classifier(read_all,predictor)


# The one typographic rule: GLiNER2 does not tell a footnote mark from an ordinary number in a table (FINDINGS §22),
# so marks are read from their symbol: "*2", "(*3)", "†1" (not inside formulas).
FOOTNOTE_MARK=re.compile(r'(?<![\w)\]^*†‡])[*†‡]\s?(\d{1,2})(?!\d)')


def footnote_mark_spans(blocks):
    """Footnote marks as spans; a mark opening a non-table block makes it a footnote line (see link_reference_entities)."""
    return [dict(block_id=b['id'],start=m.start(),end=m.end(),text=m.group(),kind='footnote',number=m.group(1),
                 identifiers=[['footnote',m.group(1)]],confidence=1.,direction=None,role='reference')
            for b in blocks if b.get('layout') not in ('formula','equation')
            for m in FOOTNOTE_MARK.finditer(b['text'][:2000])]


# Qwen checks these numberless links at query time; they are published as REFERENCES_UNCERTAIN.
CHECKED_LINK_METHODS=('described_similarity',)


def link_reference_entities(blocks,spans,embed=None):
    """The relation step. Labels: the first numbered item of a caption/table/figure/footnote/equation block (an
    equation may close with it); a step, section or clause opening any block; every footnote marker of a block that
    opens with one (a footnote line or list). Every other span is a reference. A numbered reference links to each
    block labelled with one of its (kind, number), the nearest in reading order if several; a reference without a
    number links, in its reading direction, to the block of its kind whose opening text BGE-M3 (`embed`, unit vectors)
    finds closest to it, the nearest when several are within REFERENCE_DESCRIPTION_MARGIN. Returns the links and the
    number of distinct labels."""
    order={b['id']:i for i,b in enumerate(blocks)};layout={b['id']:b.get('layout') for b in blocks}
    texts={b['id']:b['text'][:2000] for b in blocks}
    by_block={}
    for span in spans:
        by_block.setdefault(span['block_id'],[]).append(span)
    registry={};label_blocks={};labelled=set()
    def register(span,block):
        registry.setdefault((span['kind'],span['number']),[]).append((block,span))
        label_blocks.setdefault(block,span);labelled.add(id(span))
    for block,items in by_block.items():
        items.sort(key=lambda s:s['start'])
        numbered=[s for s in items if s['number'] and s['kind']!='footnote']
        # A caption/table/figure is labelled only by a table or figure number: "discovered in [3]" in a caption whose own
        # "Figure2" was not read made [3] its label (EVAL-1000142, FINDINGS §41c).
        own=[s for s in numbered if s['kind'] in ('table','figure') or s['kind'] is None and s['start']<=3] \
            if layout[block] in SELF_LABEL_LAYOUTS else numbered
        if layout[block] in LABELLED_LAYOUTS and own:
            closing=[s for s in own if s['end']>=len(texts[block].rstrip())-3]
            register(closing[-1] if layout[block] in ('formula','equation') and closing else own[0],block)
        for span in numbered:
            if span['start']<=3 and span['kind'] in SELF_LABEL_KINDS and id(span) not in labelled:
                register(span,block)
        markers=[s for s in items if s['kind']=='footnote' and s['number']]
        if markers and markers[0]['start']<=3 and layout[block] not in ('table',):
            for span in markers:
                register(span,block)
    links={};pending=[]
    for span in spans:
        if id(span) in labelled or span.get('role')=='label':continue
        source=span['block_id'];position=order[source]
        if span['number']:
            for kind,number in span.get('identifiers') or [[span['kind'],span['number']]]:
                targets=[(b,s) for b,s in registry.get((kind,number),[]) if b!=source]
                if targets:
                    # a block the label opens ("*3: Motion range…") beats one it appears inside ("*2: … *3: …")
                    target,label=min(targets,key=lambda t:(t[1]['start']>3,abs(order[t[0]]-position)))
                    links.setdefault((source,target),_reference_link(span,target,label,'identifier'))
            continue
        if layout[source] in SELF_LABEL_LAYOUTS:
            continue   # a caption or table describes itself; its "decision table" is not a pointer (FINDINGS §41c)
        later=span.get('direction')=='later'
        # Labelled items first; an unnumbered table/figure/heading/footnote is a candidate by its Surya layout type, so
        # "the following table" in a report that numbers no table still gets an (uncertain) link.
        owners={**{b:dict(kind=span['kind'],text=texts[b][:120],start=0,end=min(len(texts[b]),120),confidence=None)
                   for b in order if layout[b] in KIND_LAYOUTS.get(span['kind'],())},**label_blocks}
        same_kind=[(b,s) for b,s in owners.items() if s['kind']==span['kind'] and b!=source]
        # GLiNER2 often returns only "table" from "The following table", and its direction then reads "earlier";
        # with nothing on that side, the other side is searched (MMLB-07).
        candidates=([(b,s) for b,s in same_kind if (order[b]>position if later else order[b]<position)]
                    or [(b,s) for b,s in same_kind if (order[b]<position if later else order[b]>position)])
        if candidates:pending.append((span,candidates))
    if pending:
        wanted=list(dict.fromkeys([s['text'] for s,_ in pending]+[texts[b][:200] for _,c in pending for b,_ in c]))
        vectors=dict(zip(wanted,embed(wanted)))
        for span,candidates in pending:
            query=vectors[span['text']];position=order[span['block_id']]
            score={b:sum(x*y for x,y in zip(query,vectors[texts[b][:200]])) for b,_ in candidates}
            best=max(score.values())
            target,label=min(((b,s) for b,s in candidates if score[b]>=best-REFERENCE_DESCRIPTION_MARGIN),
                             key=lambda t:abs(order[t[0]]-position))
            links.setdefault((span['block_id'],target),_reference_link(span,target,label,'described_similarity'))
    return list(links.values()),len(registry)


def _reference_link(span,target,label,method):
    return dict(from_id=span['block_id'],to_id=target,kind='references',
        reference_type='references_'+str(label['kind'] or 'item'),from_quote=span['text'],to_quote=label['text'],
        from_char_start=span['start'],from_char_end=span['end'],to_char_start=label['start'],
        to_char_end=label['end'],link_method=method,relation_confidence=None,
        endpoint_confidences=dict(head=span['confidence'],tail=label['confidence']),
        score_semantics='endpoint_spans_only',origin='gliner2_described_relation',review_status='unreviewed')


def request_reference_entities(blocks):
    policy=reference_policy()
    result=_request_runtime('gliner2_references',dict(blocks=blocks),expected_model=policy['model'],timeout=(5,600))
    if (result.get('schema')!=REFERENCE_SCHEMA or result.get('revision')!=policy['revision']
            or not isinstance(result.get('spans'),list)):
        raise ValueError('Invalid reference entity response; restart A3 to load the reference linker')
    return result


def enrich_document_relations(tree,knowledge,request_model=None,embedding=None):
    """GLiNER2 identifies reference expressions and item labels in reading order; link_reference_entities relates them.
    Links are returned as proposals; publish_document_references makes them REFERENCES edges."""
    leaves=[l for l in tree['leaves'] if source_text_eligible(l) and not source_layout_excluded(l)]
    leaves.sort(key=lambda l:(type(l.get('reading_document_position')) is not int,l.get('reading_document_position') or 0))
    blocks=[dict(id=l['chunk_id'],text=l['text'],layout=l.get('layout_type')) for l in leaves]
    kept=[r for r in knowledge.get('source_relations',[]) if r.get('origin')!='gliner2_described_relation']
    report=dict(schema=REFERENCE_SCHEMA,inference_policy=reference_policy(),accepted_reference_relations=0,
        reference_publication='proposals_until_published',scope='direct_source_references_without_creating_entities')
    if not blocks:
        return dict(knowledge,source_relations=kept,document_relations=dict(report,status='empty',
            metrics=dict(pairs=0,spans=0,labels=0),reference_proposals=[]))
    if embedding is None:
        from .contract_pipeline_service import _BgeM3Embedding
        embedding=_BgeM3Embedding.embed_batch
    result=(request_model or request_reference_entities)(blocks)
    marks=footnote_mark_spans(blocks)
    taken={(m['block_id'],m['start']) for m in marks}
    model_spans=[x for x in result['spans'] if not (x['kind']=='footnote' and any(
        (x['block_id'],p) in taken for p in range(x['start']-1,x['end'])))]
    proposals,labels=link_reference_entities(blocks,model_spans+marks,embedding)
    return dict(knowledge,source_relations=kept,document_relations=dict(report,status='complete',
        metrics=dict(pairs=len(proposals),spans=len(result['spans']),labels=labels),reference_proposals=proposals))
