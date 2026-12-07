"""Independent, synthetic examples: not historical runs or scored interviews."""
import hashlib
import json

SOURCE = '- 🧑‍💼 (1s) 问题\n- 🙋 (2s) 原文 A，B……C\n- 🧑‍💼 (3s) 追问\n- 🙋 (4s) 回答\n'
EXECUTION = ('model_reported','model_user_confirmed','provider','host','skill_version','prompt_sha256','input_sha256')
DIMENSIONS = ('technical_correctness','completeness','relevance','clarity','evidence')


def sample():
    meta = dict(session_id='synthetic-test',date='2026-11-15',source_file='source.md',
                source_sha256=hashlib.sha256(SOURCE.encode('utf8')).hexdigest(),role=None,
                limitations=['Synthetic validator test, not an interview review.'],contract_version='1.0.2',
                run_id='synthetic-test-run',execution={k:None for k in EXECUTION})
    qs = [dict(id='Q001',timestamp_seconds=1,question='问题',answer='测试摘要',category='other',
               evidence=[dict(timestamp_seconds=2,speaker='candidate',speaker_source='candidate',
                              quote='原文 A，B',quote_type='verbatim',speaker_interpreted=None,attribution_uncertain=False)],
               scores={k:None for k in DIMENSIONS},gap_types=[],confidence='high',
               verification_status='unverified',suggested_answer=None,
               anchor=dict(start_seconds=1,end_seconds=None,speaker_source='interviewer',kind='interviewer_question',parent_id=None))]
    return meta,qs


def write(root, meta, qs, source=SOURCE):
    (root/'metadata.json').write_text(json.dumps(meta,ensure_ascii=False),encoding='utf8')
    (root/'questions.json').write_text(json.dumps(qs,ensure_ascii=False),encoding='utf8')
    (root/'source.md').write_bytes(source.encode('utf8'))
    (root/'review.md').write_text('Synthetic example only: Q001 @1s; source observation separate from interpretation.',encoding='utf8')
    (root/'action-plan.md').write_text('Synthetic exercise Q001: inspect evidence; success means exact text/role/time match.',encoding='utf8')
