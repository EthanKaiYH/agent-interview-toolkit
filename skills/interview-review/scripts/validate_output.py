"""Read-only v1.0.2 validator. Exit 0=PASS/WARNING, 1=FAIL, 2=source NOT_TESTED.

Quote matching reuses the byte-identical audited verify_citations engine.
No repair, migration, network access, scoring or knowledge writes occur here.
"""
import argparse
from collections import Counter
from datetime import date
from decimal import Decimal
import json
import math
from pathlib import Path
import sys

from contract_schema import check
from verify_citations import check_evidence, load_source, number, REDACTION, ordered_segments

SCHEMA_FILE = Path(__file__).resolve().parents[1]/'references/output-schema.json'


def strict_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key: '+key)
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError('nonstandard JSON constant: '+value)


def strict_float(value):
    result = float(value)
    if math.isfinite(result) and Decimal(value) != Decimal(str(result)):
        raise ValueError('JSON number loses precision in supported numeric format: '+value)
    return result


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'),
                      object_pairs_hook=strict_pairs, parse_constant=reject_constant, parse_float=strict_float)


def validate(folder, source=None):
    folder = Path(folder)
    issues, citations = [], []

    def issue(file, path, code, message, level='ERROR'):
        issues.append(dict(file=str(file), path=path, code=code, severity=level, message=message))

    def read(path):
        try:
            return read_json(path)
        except (OSError, UnicodeError, ValueError, RecursionError) as exc:
            issue(path, '$', 'READ_JSON', f'{type(exc).__name__}: {exc}')
            return None

    schema = read(SCHEMA_FILE)
    meta_path, qs_path = folder/'metadata.json', folder/'questions.json'
    meta, questions = read(meta_path), read(qs_path)
    if isinstance(schema, dict):
        for data, name, path in ((meta,'metadata',meta_path),(questions,'questions',qs_path)):
            check(data, schema['$defs'][name], schema,
                  lambda loc,code,msg,p=path: issue(p,loc,code,msg))
    meta = meta if isinstance(meta, dict) else {}
    questions = questions if isinstance(questions, list) else []
    for name in ('review.md', 'action-plan.md'):
        path = folder/name
        try:
            if not path.read_text(encoding='utf-8-sig').strip():
                issue(path, '$', 'EMPTY_ARTIFACT', 'required Markdown artifact is empty')
        except (OSError, UnicodeError) as exc:
            issue(path, '$', 'READ_MARKDOWN', f'{type(exc).__name__}: {exc}')
    if isinstance(meta.get('date'), str):
        try:
            date.fromisoformat(meta['date'])
        except ValueError:
            issue(meta_path, '$.date', 'DATE', 'expected a real ISO calendar date YYYY-MM-DD')
    execution = meta.get('execution')
    if isinstance(execution, dict):
        unknown = [k for k,v in execution.items() if v is None]
        if unknown:
            issue(meta_path, '$.execution', 'UNKNOWN_EXECUTION', 'unknown fields retained as null: '+', '.join(unknown), 'WARNING')
        reported, confirmed = execution.get('model_reported'), execution.get('model_user_confirmed')
        different = isinstance(reported,str) and isinstance(confirmed,str) and reported != confirmed
        if different:
            issue(meta_path, '$.execution.model_reported', 'MODEL_LABEL_DIFFERENCE',
                  'reported and user-confirmed labels differ; preserve values and sources', 'WARNING')
    else:
        different = False
    identity = meta.get('model_identity')
    if isinstance(identity, dict):
        if identity.get('status') == 'conflict':
            issue(meta_path, '$.model_identity', 'MODEL_IDENTITY_CONFLICT', 'explicit provenance conflict preserved', 'WARNING')
        sources = identity.get('sources')
        sources = sources if isinstance(sources,list) else []
        for key, kind in (('model_reported','model_reported'),('model_user_confirmed','user_confirmed')):
            value = execution.get(key) if isinstance(execution,dict) else None
            if isinstance(value,str) and not any(isinstance(s,dict) and s.get('kind')==kind and s.get('value')==value for s in sources):
                issue(meta_path, '$.model_identity.sources', 'PROVENANCE_VALUE_MISSING', 'sources must retain exact execution.'+key)
        if different and identity.get('status') == 'unknown':
            issue(meta_path, '$.model_identity.status', 'UNRESOLVED_MODEL_LABELS', 'different labels require documented comparison', 'WARNING')
        if different and identity.get('status') == 'consistent' and not identity.get('note'):
            issue(meta_path, '$.model_identity.note', 'MODEL_COMPARISON_NOTE', 'label variants require an explicit comparison note; never silently reconcile')
    elif different:
        issue(meta_path, '$.model_identity', 'PROVENANCE_REQUIRED', 'different model labels require model_identity with original sources')

    indexed, anchors = {}, {}
    for i,q in enumerate(questions):
        if not isinstance(q,dict):
            continue
        qid = q.get('id'); loc = f'$[{i}]'
        if isinstance(qid,str) and qid.strip():
            if qid in indexed:
                issue(qs_path,loc+'.id','DUPLICATE_ID','duplicate id '+qid)
            else:
                indexed[qid] = (i,q)
        a = q.get('anchor')
        if not isinstance(a,dict):
            continue
        anchors[i] = a
        start, end, timestamp = number(a.get('start_seconds')), number(a.get('end_seconds')), number(q.get('timestamp_seconds'))
        if start is not None and timestamp is not None and start != timestamp:
            issue(qs_path,loc+'.anchor.start_seconds','ANCHOR_TIMESTAMP','must equal timestamp_seconds')
        if start is not None and end is not None and end < start:
            issue(qs_path,loc+'.anchor.end_seconds','ANCHOR_ORDER','end precedes start')
        kind, role, parent = a.get('kind'), a.get('speaker_source'), a.get('parent_id')
        expected = {'interviewer_question':'interviewer','followup':'interviewer','candidate_question':'candidate'}
        if isinstance(kind,str) and kind in expected and role != expected[kind]:
            issue(qs_path,loc+'.anchor.speaker_source','ANCHOR_KIND_SPEAKER','kind conflicts with source role')
        if kind == 'followup' and parent is None:
            issue(qs_path,loc+'.anchor.parent_id','FOLLOWUP_PARENT','followup requires parent_id')
        if kind == 'interviewer_question' and parent is not None:
            issue(qs_path,loc+'.anchor.parent_id','ROOT_PARENT','root interviewer_question must have null parent_id; use followup for interviewer chains')
    for i,a in anchors.items():
        parent = a.get('parent_id'); loc = f'$[{i}].anchor.parent_id'
        if not isinstance(parent,str) or not parent.strip():
            continue
        if parent not in indexed:
            issue(qs_path,loc,'PARENT_MISSING','parent_id not present in this run')
            continue
        pi,pq = indexed[parent]
        if pi == i:
            issue(qs_path,loc,'SELF_PARENT','question cannot parent itself')
        pa = pq.get('anchor')
        if not isinstance(pa,dict):
            issue(qs_path,loc,'PARENT_INVALID','referenced parent has no valid anchor')
            continue
        start, end, ps, pe = [number(v) for v in (a.get('start_seconds'),a.get('end_seconds'),pa.get('start_seconds'),pa.get('end_seconds'))]
        if start is not None and ps is not None and start < ps:
            issue(qs_path,loc,'PARENT_TIME','child begins before parent')
        if pe is not None and ((start is not None and start > pe) or (end is not None and end > pe)):
            issue(qs_path,loc,'PARENT_INTERVAL','child lies outside explicitly bounded parent chain')
    done = set()
    for qid in indexed:
        chain, positions, current = [], {}, qid
        while isinstance(current,str) and current in indexed and current not in done:
            if current in positions:
                i,_ = indexed[current]
                issue(qs_path,f'$[{i}].anchor.parent_id','PARENT_CYCLE','cycle in parent chain')
                break
            positions[current] = len(chain); chain.append(current)
            _,q = indexed[current]; a = q.get('anchor')
            current = a.get('parent_id') if isinstance(a,dict) else None
        done.update(chain)

    # Explicit --source only: never silently trust stale historic source_file.
    try:
        parsed = load_source(source)
    except (ValueError, OverflowError, RecursionError) as exc:
        parsed = dict(reliable=False, events=[], errors=[dict(line=None,reason=str(exc))])
    source_check = 'UNKNOWN'
    if parsed.get('sha256'):
        source_check = 'MATCH' if parsed['sha256']==meta.get('source_sha256') else 'MISMATCH'
        if source_check == 'MISMATCH':
            issue(meta_path,'$.source_sha256','SOURCE_HASH','does not match original source bytes')
    if not parsed.get('reliable'):
        for error in parsed.get('errors',[]):
            issue(source or '<source not supplied>', 'L'+str(error.get('line')) if error.get('line') else '$',
                  'SOURCE_NOT_TESTED', error.get('reason','source unavailable'), 'NOT_TESTED')
    elif parsed.get('duplicate_timestamps'):
        issue(source,'$','DUPLICATE_SOURCE_TIMESTAMPS','multiple original events retained; use text, role and source line', 'WARNING')

    for i,q in enumerate(questions):
        if not isinstance(q,dict):
            continue
        a = q.get('anchor'); loc = f'$[{i}]'
        if isinstance(a,dict) and parsed.get('reliable') and number(a.get('start_seconds')) is not None:
            rows = [r for r in parsed['events'] if number(r['timestamp_seconds'])==number(a['start_seconds'])]
            if not rows:
                issue(qs_path,loc+'.anchor.start_seconds','ANCHOR_SOURCE_TIME','no original event at anchor start')
            elif not any(r['speaker']==a.get('speaker_source') for r in rows):
                issue(qs_path,loc+'.anchor.speaker_source','ANCHOR_SOURCE_ROLE','source label differs at anchor start')
        correction = q.get('dialogue_correction')
        if isinstance(correction,dict) and parsed.get('reliable') and number(correction.get('timestamp_seconds')) is not None:
            if not any(number(r['timestamp_seconds'])==number(correction['timestamp_seconds']) for r in parsed['events']):
                issue(qs_path,loc+'.dialogue_correction.timestamp_seconds','CORRECTION_TIME','no source event at correction timestamp')
        evidence = q.get('evidence')
        if not isinstance(evidence,list):
            continue
        for j,e in enumerate(evidence):
            ep = f'{loc}.evidence[{j}]'
            invalid = []
            if isinstance(schema,dict):
                check(e,schema['$defs']['evidence'],schema,lambda *args: invalid.append(args),ep)
            if not isinstance(schema,dict) or invalid or not isinstance(e,dict):
                citations.append(dict(location=ep,status='FAIL',declared_quote_type=e.get('quote_type') if isinstance(e,dict) and isinstance(e.get('quote_type'),str) else None,counted_verbatim=False))
                continue
            before = len(issues)
            if e['speaker'] != e['speaker_source']:
                issue(qs_path,ep+'.speaker','SPEAKER_ALIAS','speaker must preserve speaker_source; interpretation belongs in speaker_interpreted')
            if e['speaker_interpreted'] is not None and e['speaker_interpreted'] != e['speaker_source'] and not e['attribution_uncertain']:
                issue(qs_path,ep+'.attribution_uncertain','INTERPRETATION_UNCERTAINTY','different interpreted role requires explicit uncertainty')
            result = check_evidence(e,parsed,ep,q.get('id') if isinstance(q.get('id'),str) else None)
            if REDACTION.search(e['quote']) and e['quote_type'] != 'redacted':
                issue(qs_path,ep+'.quote_type','REDACTION_TYPE','privacy removal requires quote_type=redacted')
            if e['quote_type']=='redacted' and parsed.get('reliable'):
                candidates = [r for r in parsed['events'] if number(r['timestamp_seconds'])==number(e['timestamp_seconds']) and r['speaker']==e['speaker_source']]
                if not any(ordered_segments(e['quote'],r['text'],REDACTION) for r in candidates):
                    issue(qs_path,ep+'.quote','REDACTION_SEGMENTS','redacted requires explicit privacy marker and retained original segments')
            for finding in result['issues']:
                level = {'FAIL':'ERROR','WARNING':'WARNING','NOT_TESTED':'NOT_TESTED'}[finding['status']]
                issue(qs_path,ep,finding['code'],finding['description'],level)
            local_error = any(x['severity']=='ERROR' for x in issues[before:])
            result['counted_verbatim'] = e['quote_type']=='verbatim' and result.get('same_event_check')=='PASS' and source_check=='MATCH' and not local_error
            result['declared_quote_type'] = e['quote_type']
            if local_error:
                result['status'] = 'FAIL'
            citations.append(result)
    counts = meta.get('counts')
    if isinstance(counts,dict):
        kinds = Counter(a.get('kind') for a in anchors.values() if isinstance(a.get('kind'),str))
        for key,kind in [('interviewer_questions','interviewer_question'),('followups','followup'),('candidate_questions','candidate_question'),('coding_events','coding_event')]:
            if key in counts and isinstance(counts[key],int) and not isinstance(counts[key],bool) and counts[key] != kinds[kind]:
                issue(meta_path,'$.counts.'+key,'COUNT_MISMATCH','must count this anchor.kind category separately')
        if 'unpaired_questions' in counts:
            issue(meta_path,'$.counts.unpaired_questions','UNPAIRED_SEMANTICS','unpaired semantic count requires manual review','NOT_TESTED')
    errors = [f"{x['file']}::{x['path']} [{x['code']}] {x['message']}" for x in issues if x['severity']=='ERROR']
    warnings = [f"{x['file']}::{x['path']} [{x['code']}] {x['message']}" for x in issues if x['severity']=='WARNING']
    citation_status = 'NOT_TESTED' if not parsed.get('reliable') else ('FAIL' if source_check!='MATCH' or not citations or any(x.get('status')=='FAIL' for x in citations) else 'PASS')
    result_status = 'FAIL' if errors else ('NOT_TESTED' if not parsed.get('reliable') else ('WARNING' if warnings else 'PASS'))
    return dict(contract_version='1.0.2',status=result_status,errors=errors,warnings=warnings,issues=issues,
                source_check=source_check,source_parse={k:v for k,v in parsed.items() if k!='events'},
                citation_check=citation_status,questions=len(questions),evidence=len(citations),citations=citations,
                verbatim_declared=sum(c.get('declared_quote_type')=='verbatim' for c in citations),
                verbatim_passed=sum(c['counted_verbatim'] for c in citations),
                non_verbatim=sum(c.get('declared_quote_type') in ('redacted','paraphrase') for c in citations),
                markdown_semantics='NOT_TESTED',external_fact_verification='NOT_TESTED')


def main():
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',nargs='+'); parser.add_argument('--source')
    args = parser.parse_args()
    results = [validate(folder,args.source) for folder in args.folder]
    seen = {}
    for folder,result in zip(args.folder,results):
        try:
            meta = read_json(Path(folder)/'metadata.json')
        except (OSError, UnicodeError, ValueError, RecursionError):
            continue
        run_id = meta.get('run_id') if isinstance(meta,dict) else None
        if isinstance(run_id,str) and run_id.strip():
            if run_id in seen:
                message = f'{folder}/metadata.json::$.run_id [DUPLICATE_RUN_ID] already used by {seen[run_id]}'
                result['errors'].append(message)
                result['issues'].append(dict(file=str(Path(folder)/'metadata.json'),path='$.run_id',code='DUPLICATE_RUN_ID',severity='ERROR',message=message))
                result['status']='FAIL'
            else:
                seen[run_id]=folder
    result = results[0] if len(results)==1 else dict(runs=results,status='FAIL' if any(r['errors'] for r in results) else ('NOT_TESTED' if any(r['citation_check']=='NOT_TESTED' for r in results) else ('WARNING' if any(r['warnings'] for r in results) else 'PASS')))
    # Escaped output is still UTF-8 JSON and safely reports even malformed
    # surrogate characters in input keys/IDs without a second output exception.
    print(json.dumps(result,ensure_ascii=True,indent=2,allow_nan=False))
    return 1 if any(r['errors'] for r in results) else (2 if any(r['citation_check']=='NOT_TESTED' for r in results) else 0)


if __name__ == '__main__':
    raise SystemExit(main())
