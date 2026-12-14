"""GLiNER2 identity/topic/polarity classification and NLI source entailment.

This module does not write to the graph. Scores are uncalibrated model outputs;
passing the operational threshold is not a claim of measured accuracy.
"""
import math
import json
import unicodedata
import hashlib

# Multilingual (mDeBERTa-v3) so references and identities also work on non-English documents; same checkpoint as Contract Guard.
MODEL_ID='fastino/gliner2-multi-v1'
REVISION='ce747d79a8e362d3dee0b0b26d1201f7f1a8615a'
RELATION_REVIEW_SCHEMA='gliner2-nli-entity-relation-support-v3-direct'
NLI_MODEL_ID='cross-encoder/nli-deberta-v3-xsmall'
NLI_REVISION='a150876415327c80daeff35ca6f68f5ed8cf5c24'
NLI_SCHEMA='directed-source-entailment-v1'
NLI_LABELS=('contradiction','entailment','neutral')
PASSAGE_REVIEW_SCHEMA='gliner2-specific-passage-link-v1'
PASSAGE_LINK_LABELS={
    'specific_subject_link':'The passages concern the same identifiable subject, and provide a description, specification, condition, example, or complementary details about that subject.',
    'surface_overlap':'Only generic wording or similar words are shared. The passages do not identify the same specific subject.',
    'different_subjects':'The passages refer to different subjects or meanings, without a grounded topical connection.',
    'uncertain':'The fragments provide too little information to establish a specific subject connection.',
}
RELATION_KIND_LABELS={
    'direct_relation':'The source directly states a concrete functional, structural, spatial, or design relationship between the two entities themselves. The entities actually provide, use, include or interact with each other.',
    'information_about':'One entity supplies descriptions, videos, examples or other information about the other entity, rather than a concrete functional or structural relation between the entities themselves.',
    'co_occurrence':'The source only co-mentions the names or labels, without establishing a concrete relationship between the entities.',
    'uncertain':'The source is insufficient to decide what kind of connection the entities have.',
}


def direct_relation_supported(decision,claim=None):
    scores=decision.get('relation_kind_scores')
    if claim is not None and decision.get('relation_kind_digest')!=source_claim_digest(claim):return False
    return (isinstance(scores,list) and len(scores)==2 and all(isinstance(s,dict)
        and set(s)==set(RELATION_KIND_LABELS)
        and all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1 for v in s.values())
        and s['direct_relation']>=.9
        and s['direct_relation']-max(v for k,v in s.items() if k!='direct_relation')>=.1 for s in scores))
RELATION_SUPPORT_LABELS={
    'affirmed':'The source explicitly affirms the proposed directed relationship as stated.',
    'negated':'The source explicitly denies or excludes the proposed relationship.',
    'conditional':'The relationship is only stated under a condition or exception, not as an unconditional fact.',
    'uncertain':'The source does not establish the relationship, including mere comparison, co-occurrence or different attribution.',
}


def relation_claim_verdict(scores):
    if (not isinstance(scores,list) or len(scores)!=2 or any(not isinstance(s,dict)
            or set(s)!=set(RELATION_SUPPORT_LABELS) or any(type(v) not in (int,float)
                or not math.isfinite(v) or not 0<=v<=1 for v in s.values()) for s in scores)):
        raise ValueError('Invalid entity relation support scores')
    winners=[max(s,key=s.get) for s in scores]
    if winners[0]!=winners[1]:return 'unresolved','presentation_disagreement'
    if winners[0]=='uncertain':return 'unresolved','model_uncertain'
    winner=winners[0]
    if all(s[winner]>=.9 and s[winner]-max(v for k,v in s.items() if k!=winner)>=.1 for s in scores):
        return winner,'consistent_source_support_classification'
    return 'unresolved','insufficient_source_support'


def source_claim_digest(claim):
    return hashlib.sha256(json.dumps([claim.get(k) for k in ('head','tail','predicate','source','target_source')],
        ensure_ascii=False).encode()).hexdigest()


def relation_hypotheses(claim,polarity):
    """Render the fixed ontology; a trained model decides source entailment."""
    a,b=claim['head'],claim['tail'];negative=polarity=='negated'
    forms={
        'part of':(f'{a} is {"not " if negative else ""}part of {b}.',f'{b} does not include {a} as a part.' if negative else f'{b} includes {a} as a part.'),
        'located in':(f'{a} is {"not " if negative else ""}located in {b}.',f'{a} is not situated in {b}.' if negative else f'{a} is situated in {b}.'),
        'designed by':(f'{a} was {"not " if negative else ""}designed by {b}.',f'{b} did not design {a}.' if negative else f'{b} designed {a}.'),
        'supports':(f'{a} does not support {b}.' if negative else f'{a} supports {b}.',f'{b} is {"not " if negative else ""}supported by {a}.'),
        'integrates with':(f'{a} does not integrate with {b}.' if negative else f'{a} integrates with {b}.',f'{a} does not have integration with {b}.' if negative else f'{a} has integration with {b}.'),
    }
    if claim['predicate'] not in forms:raise ValueError('Unsupported entailment predicate')
    return forms[claim['predicate']]


def source_entailment_supported(proof,polarity,claim=None):
    if not isinstance(proof,dict) or proof.get('schema')!=NLI_SCHEMA or proof.get('model')!=NLI_MODEL_ID or proof.get('revision')!=NLI_REVISION:
        return False
    if claim is not None and proof.get('claim_digest')!=source_claim_digest(claim):return False
    rows=proof.get(polarity)
    if not isinstance(rows,list) or len(rows)!=2:return False
    for row in rows:
        if (not isinstance(row,dict) or set(row)!=set(NLI_LABELS)
                or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in row.values())
                or abs(sum(row.values())-1)>.02):return False
        if row['entailment']<.9 or row['entailment']-max(row['contradiction'],row['neutral'])<.1:return False
    return True


def infer_source_entailment(claims):
    """Check quoted premises with a small trained NLI model, without truncation."""
    import os,torch
    from pathlib import Path
    from .inference_runtime_service import TextModelRuntime,gpu_stage,model_inputs,run_batches
    runtime=TextModelRuntime();proofs=[]
    try:
        with gpu_stage(),torch.inference_mode():
            location=Path(os.getenv('NLI_MODEL_PATH','scratch/a3-models/nli-deberta-v3-xsmall'))
            revision=json.loads((location/'source_revision.json').read_text(encoding='utf-8'))
            if revision!=dict(model=NLI_MODEL_ID,revision=NLI_REVISION):raise ValueError('NLI checkpoint revision mismatch')
            tokenizer,network=runtime.get(str(location.resolve()),True)
            if tuple(network.config.id2label[i] for i in range(3))!=NLI_LABELS:raise ValueError('NLI label mapping mismatch')
            pairs=[];bindings=[]
            for claim in claims:
                proof=dict(id=claim['id'],schema=NLI_SCHEMA,model=NLI_MODEL_ID,revision=NLI_REVISION,
                           claim_digest=source_claim_digest(claim),affirmed=[],negated=[])
                premise=claim['source']+('\n\n'+claim['target_source'] if claim.get('target_source') else '')
                for polarity in ('affirmed','negated'):
                    for hypothesis in relation_hypotheses(claim,polarity):
                        if len(tokenizer(premise,hypothesis,truncation=False)['input_ids'])>512:
                            proof['reason']='source_entailment_context_budget_exceeded';continue
                        pairs.append((premise,hypothesis));bindings.append((proof,polarity))
                proofs.append(proof)
            def score(batch):
                inputs=tokenizer([p[0] for p in batch],[p[1] for p in batch],padding=True,truncation=False,return_tensors='pt')
                return network(**model_inputs(inputs,network)).logits.float().softmax(-1).cpu().tolist()
            for (proof,polarity),values in zip(bindings,run_batches(pairs,8,score,torch)):
                proof[polarity].append(dict(zip(NLI_LABELS,values)))
        return proofs
    finally:runtime.park()


def infer_relation_claims(claims,predictor=None,entailment_scorer=None):
    """Review relation proposals with the existing lightweight GLiNER2 model."""
    if (not isinstance(claims,list) or len(claims)>512 or len({c.get('id') for c in claims})!=len(claims)):
        raise ValueError('Invalid relation review batch')
    for claim in claims:
        if (any(not isinstance(claim.get(k),str) or not claim[k].strip() for k in ('id','head','tail','predicate','source'))
                or claim['head'] not in claim['source']
                or claim['tail'] not in (claim.get('target_source') or claim['source'])):
            raise ValueError('Relation review endpoints must occur in original quotations')
    def review_all(model):
        decisions=[]
        for claim in claims:
            relationship=claim['head']+' -- '+claim['predicate']+' --> '+claim['tail']
            quoted='Source passage:\n'+claim['source']
            if claim.get('target_source'):quoted+='\n\nTarget source passage:\n'+claim['target_source']
            proposed='Proposed directed relationship:\n'+relationship
            if len((quoted+' '+proposed).split())>1800:
                decisions.append(dict(id=claim['id'],status='unresolved',reason='review_context_budget_exceeded',
                                      scores=[],raw_outputs=[]));continue
            raw=[model.classify_text(text,{'relation_support':dict(labels=RELATION_SUPPORT_LABELS,
                    multi_label=True,class_act='softmax',cls_threshold=0.,top_k=len(RELATION_SUPPORT_LABELS))},
                    include_confidence=True,max_len=2048)
                 for text in (quoted+'\n\n'+proposed,proposed+'\n\n'+quoted)]
            scores=[read_scores(r,task='relation_support',labels=RELATION_SUPPORT_LABELS) for r in raw]
            status,reason=relation_claim_verdict(scores)
            endpoints='Entity A: '+claim['head']+'\nEntity B: '+claim['tail']
            kind_raw=[model.classify_text(text,{'source_relation_kind':dict(labels=RELATION_KIND_LABELS,
                multi_label=True,class_act='softmax',cls_threshold=0.,top_k=4)},include_confidence=True,max_len=2048)
                for text in (quoted+'\n\n'+endpoints,endpoints+'\n\n'+quoted)]
            decision=dict(id=claim['id'],status=status,reason=reason,scores=scores,raw_outputs=raw,
                relation_kind_digest=source_claim_digest(claim),relation_kind_raw_outputs=kind_raw,
                relation_kind_scores=[read_scores(r,task='source_relation_kind',labels=RELATION_KIND_LABELS) for r in kind_raw])
            if status in {'affirmed','negated'} and not direct_relation_supported(decision,claim):
                decision.update(status='unresolved',reason='information_about_or_no_direct_relation')
            decisions.append(decision)
        return dict(schema=RELATION_REVIEW_SCHEMA,model=MODEL_ID,revision=REVISION,decisions=decisions,
                    policy='uncalibrated_model_review_not_human_verification')
    result=run_with_classifier(review_all,predictor) if claims else dict(schema=RELATION_REVIEW_SCHEMA,
        model=MODEL_ID,revision=REVISION,decisions=[])
    if claims:
        proofs=(entailment_scorer or infer_source_entailment)(claims)
        if len(proofs)!=len(claims) or {p['id'] for p in proofs}!={c['id'] for c in claims}:
            raise ValueError('Incomplete source entailment review')
        by_id={p['id']:p for p in proofs};by_claim={c['id']:c for c in claims}
        for decision in result['decisions']:
            proof=by_id[decision['id']];decision['source_entailment']=proof
            if decision['status'] in {'affirmed','negated'} and not source_entailment_supported(proof,decision['status'],by_claim[decision['id']]):
                decision.update(status='unresolved',reason='quoted_source_does_not_entail_directed_claim')
    return result


def passage_link_supported(decision):
    scores=decision.get('scores')
    return (isinstance(scores,list) and len(scores)==2 and all(isinstance(s,dict)
        and set(s)==set(PASSAGE_LINK_LABELS)
        and all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1 for v in s.values())
        and s['specific_subject_link']>=.9
        and s['specific_subject_link']-max(v for k,v in s.items() if k!='specific_subject_link')>=.1 for s in scores))


def passage_pair_digest(pair):
    return hashlib.sha256(json.dumps([pair['source'],pair['target']],ensure_ascii=False).encode()).hexdigest()


def infer_passage_links(pairs,predictor=None):
    if (not isinstance(pairs,list) or len(pairs)>128 or len({p.get('id') for p in pairs})!=len(pairs)
            or any(any(not isinstance(p.get(k),str) or not p[k].strip() for k in ('id','source','target')) for p in pairs)):
        raise ValueError('Invalid passage review batch')
    def review(model):
        decisions=[]
        for pair in pairs:
            texts=['Passage A:\n'+a+'\n\nPassage B:\n'+b for a,b in
                   ((pair['source'],pair['target']),(pair['target'],pair['source']))]
            if any(len(text.split())>1800 for text in texts):
                decisions.append(dict(id=pair['id'],pair_digest=passage_pair_digest(pair),accepted=False,reason='context_budget_exceeded',scores=[]));continue
            raw=[model.classify_text(text,{'passage_link':dict(labels=PASSAGE_LINK_LABELS,multi_label=True,
                 class_act='softmax',cls_threshold=0.,top_k=4)},include_confidence=True,max_len=2048) for text in texts]
            decision=dict(id=pair['id'],pair_digest=passage_pair_digest(pair),scores=[read_scores(value,task='passage_link',labels=PASSAGE_LINK_LABELS) for value in raw],raw_outputs=raw)
            decision.update(accepted=passage_link_supported(decision))
            decision['reason']='specific_subject_link' if decision['accepted'] else 'no_consistent_specific_subject_support'
            decisions.append(decision)
        return dict(schema=PASSAGE_REVIEW_SCHEMA,model=MODEL_ID,revision=REVISION,decisions=decisions)
    return run_with_classifier(review,predictor) if pairs else dict(schema=PASSAGE_REVIEW_SCHEMA,model=MODEL_ID,revision=REVISION,decisions=[])


def request_passage_links(pairs):
    import requests
    from django.conf import settings
    response=requests.post(settings.RAG_INFERENCE_URL.rstrip('/')+'/rag/gliner2_passages',json=dict(pairs=pairs),timeout=(5,600))
    response.raise_for_status()
    result=response.json()
    if result.get('schema')!=PASSAGE_REVIEW_SCHEMA or result.get('model')!=MODEL_ID or result.get('revision')!=REVISION:
        raise ValueError('Passage review runtime is outdated or invalid')
    return result


def read_scores(result,task,labels):
    rows=result.get(task)
    if not isinstance(rows,list) or len(rows)!=len(labels):
        raise ValueError('Classifier must return every actual label score')
    scores={}
    for row in rows:
        label=row.get('label');score=row.get('confidence')
        if label not in labels or label in scores or isinstance(score,bool) or not isinstance(score,(int,float)) or not math.isfinite(score) or not 0<=score<=1:
            raise ValueError('Invalid identity label scores')
        scores[label]=float(score)
    return scores


_classifier=None


def run_with_classifier(operation,predictor=None):
    """One GLiNER2 checkpoint, read from disk once and kept in RAM; it sits on the GPU only while it runs, since a
    4 GB GPU must also hold OCR and NER. unload_classifier drops it (idle cleanup)."""
    global _classifier
    if predictor is not None:
        return operation(predictor)
    import torch
    if _classifier is None:
        import os
        from gliner2 import GLiNER2
        _classifier=GLiNER2.from_pretrained(os.getenv('GLINER2_MODEL_PATH',
            'scratch/a3-models/gliner2-multi-v1'),map_location='cpu',quantize=True,local_files_only=True).eval()
    try:
        return operation(_classifier.to('cuda'))
    finally:
        _classifier.to('cpu')
        torch.cuda.empty_cache()


def unload_classifier():
    global _classifier
    _classifier=None
    import gc
    gc.collect()
