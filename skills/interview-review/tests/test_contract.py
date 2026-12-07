import copy
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0,str(SCRIPTS))
from validate_output import validate
from support import sample, write, SOURCE, EXECUTION, DIMENSIONS


class ContractTests(unittest.TestCase):
    def run_case(self, mutate=None, source=SOURCE, supplied=True):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); m,q=sample()
            if mutate:
                mutate(m,q)
            write(root,m,q,source)
            return validate(root,root/'source.md' if supplied else None)

    def codes(self,result):
        return {x['code'] for x in result['issues']}

    def test_valid_shape_and_exact_verbatim_count(self):
        result=self.run_case()
        self.assertEqual(result['errors'],[])
        self.assertEqual(result['verbatim_passed'],1)
        self.assertEqual(result['citation_check'],'PASS')

    def test_duplicate_id(self):
        self.assertIn('DUPLICATE_ID',self.codes(self.run_case(lambda m,q:q.append(copy.deepcopy(q[0])))))

    def test_unknown_execution_null_is_not_fabricated(self):
        result=self.run_case()
        self.assertIn('UNKNOWN_EXECUTION',self.codes(result))
        self.assertEqual(result['status'],'WARNING')

    def test_source_missing_is_not_tested(self):
        result=self.run_case(supplied=False)
        self.assertEqual(result['citation_check'],'NOT_TESTED')
        self.assertEqual(result['status'],'NOT_TESTED')
        self.assertEqual(result['verbatim_passed'],0)

    def test_bad_or_partially_parsed_source_never_passes(self):
        result=self.run_case(source=SOURCE+'- 🙋 (bad) lost dialogue')
        self.assertEqual(result['citation_check'],'NOT_TESTED')
        self.assertEqual(result['verbatim_passed'],0)

    def test_source_hash_mismatch_invalidates_counts(self):
        result=self.run_case(lambda m,q:m.update(source_sha256='0'*64))
        self.assertIn('SOURCE_HASH',self.codes(result))
        self.assertEqual(result['verbatim_passed'],0)
        self.assertEqual(result['citation_check'],'FAIL')

    def test_false_verbatim_and_wrong_source_speaker(self):
        def mutate(m,q):
            q[0]['evidence'][0].update(quote='不存在',speaker='interviewer',speaker_source='interviewer')
        result=self.run_case(mutate)
        self.assertIn('UNMATCHED_VERBATIM',self.codes(result))
        self.assertIn('SOURCE_SPEAKER_MISMATCH',self.codes(result))
        self.assertEqual(result['verbatim_passed'],0)

    def test_non_verbatim_never_increments_even_when_text_is_exact(self):
        for kind in ['paraphrase','redacted']:
            with self.subTest(kind=kind):
                r=self.run_case(lambda m,q:q[0]['evidence'][0].update(quote_type=kind))
                self.assertEqual(r['verbatim_passed'],0)
                self.assertEqual(r['non_verbatim'],1)

    def test_redacted_explicit_marker_and_retained_text(self):
        source='- 🧑‍💼 (1s) 问题\n- 🙋 (2s) 我是某人，是学生\n'
        def mutate(m,q):
            m['source_sha256']=hashlib.sha256(source.encode('utf8')).hexdigest()
            q[0]['evidence'][0].update(quote_type='redacted',quote='我是〔姓名已隐去〕，是学生')
        r=self.run_case(mutate,source=source)
        self.assertEqual(r['errors'],[])
        self.assertEqual(r['verbatim_passed'],0)
        self.assertEqual(r['non_verbatim'],1)

    def test_marker_only_or_unmarked_redaction_rejected(self):
        for kind in ['verbatim','redacted','paraphrase']:
            r=self.run_case(lambda m,q:q[0]['evidence'][0].update(quote='〔姓名已隐去〕',quote_type=kind))
            self.assertTrue(r['errors'])
            self.assertEqual(r['verbatim_passed'],0)

    def test_native_ellipsis_passes_editorial_ellipsis_fails(self):
        self.assertEqual(self.run_case(lambda m,q:q[0]['evidence'][0].update(quote='B……C'))['verbatim_passed'],1)
        self.assertIn('UNMATCHED_VERBATIM',self.codes(self.run_case(lambda m,q:q[0]['evidence'][0].update(quote='原文……C'))))

    def test_legacy_speaker_cannot_overwrite_source(self):
        r=self.run_case(lambda m,q:q[0]['evidence'][0].update(speaker='unknown'))
        self.assertIn('SPEAKER_ALIAS',self.codes(r))
        self.assertEqual(r['verbatim_passed'],0)

    def test_interpretation_is_preserved_and_requires_uncertainty(self):
        def mutate(m,q):q[0]['evidence'][0].update(speaker_interpreted='interviewer',attribution_uncertain=True)
        r=self.run_case(mutate)
        self.assertEqual(r['errors'],[])
        self.assertEqual(r['verbatim_passed'],1)
        r=self.run_case(lambda m,q:q[0]['evidence'][0].update(speaker_interpreted='interviewer'))
        self.assertIn('INTERPRETATION_UNCERTAINTY',self.codes(r))

    def test_missing_anchor(self):
        self.assertIn('REQUIRED',self.codes(self.run_case(lambda m,q:q[0].pop('anchor'))))

    def test_anchor_time_equality_and_order(self):
        for change,code in [({'start_seconds':2},'ANCHOR_TIMESTAMP'),({'end_seconds':0},'ANCHOR_ORDER'),({'start_seconds':100},'ANCHOR_SOURCE_TIME'),({'speaker_source':'candidate'},'ANCHOR_SOURCE_ROLE')]:
            with self.subTest(change=change):
                self.assertIn(code,self.codes(self.run_case(lambda m,q:q[0]['anchor'].update(change))))

    def test_followup_requires_existing_parent(self):
        for parent,code in [(None,'FOLLOWUP_PARENT'),('missing','PARENT_MISSING'),('Q001','SELF_PARENT')]:
            r=self.run_case(lambda m,q:q[0]['anchor'].update(kind='followup',parent_id=parent))
            self.assertIn(code,self.codes(r))

    def chain(self,q):
        child=copy.deepcopy(q[0]); child.update(id='Q002',timestamp_seconds=3)
        child['anchor'].update(kind='followup',start_seconds=3,parent_id='Q001')
        child['evidence'][0].update(timestamp_seconds=4,quote='回答')
        q.append(child)

    def test_valid_parent_chain_and_duplicate_time_distinction(self):
        r=self.run_case(lambda m,q:self.chain(q))
        self.assertEqual(r['errors'],[])
        self.assertEqual(r['verbatim_passed'],2)

    def test_parent_cycles_do_not_recurse_or_crash(self):
        def mutate(m,q):
            self.chain(q)
            q[0]['anchor'].update(kind='followup',parent_id='Q002')
        self.assertIn('PARENT_CYCLE',self.codes(self.run_case(mutate)))

    def test_parent_temporal_bounds(self):
        def mutate(m,q):
            self.chain(q);q[0]['anchor']['end_seconds']=2
        self.assertIn('PARENT_INTERVAL',self.codes(self.run_case(mutate)))

    def test_candidate_kind_and_separate_counts(self):
        def mutate(m,q):
            q[0].update(timestamp_seconds=2)
            q[0]['anchor'].update(start_seconds=2,kind='candidate_question',speaker_source='candidate')
            m['counts']={'candidate_questions':1,'interviewer_questions':0}
        self.assertEqual(self.run_case(mutate)['errors'],[])
        def wrong(m,q):mutate(m,q);m['counts']['interviewer_questions']=1
        self.assertIn('COUNT_MISMATCH',self.codes(self.run_case(wrong)))

    def test_dialogue_correction_does_not_prove_external_facts(self):
        r=self.run_case(lambda m,q:q[0].update(dialogue_correction={'status':'corrected_in_interview','timestamp_seconds':3}))
        self.assertEqual(r['errors'],[])
        self.assertEqual(r['external_fact_verification'],'NOT_TESTED')
        r=self.run_case(lambda m,q:q[0].update(dialogue_correction={'status':'corrected_in_interview','timestamp_seconds':99}))
        self.assertIn('CORRECTION_TIME',self.codes(r))

    def test_model_conflict_preserves_raw_provenance(self):
        def mutate(m,q):
            m['execution'].update(model_reported='Example model A',model_user_confirmed='Example model B')
            m['model_identity']={'status':'conflict','sources':[
                dict(file='legacy/metadata.json',location='$.model',value='Example model A',kind='model_reported'),
                dict(file='<user request>',location='message 2',value='Example model B',kind='user_confirmed'),
                dict(file='legacy/model.txt',location='L1',value='Example engine',kind='model_reported')]}
        r=self.run_case(mutate)
        self.assertEqual(r['errors'],[])
        self.assertIn('MODEL_IDENTITY_CONFLICT',self.codes(r))
        self.assertEqual(r['status'],'WARNING')

    def test_conflict_without_provenance_is_error(self):
        r=self.run_case(lambda m,q:m['execution'].update(model_reported='A',model_user_confirmed='B'))
        self.assertIn('PROVENANCE_REQUIRED',self.codes(r))

    def test_false_provenance_values_are_error(self):
        def mutate(m,q):
            m['execution'].update(model_reported='A',model_user_confirmed='B')
            m['model_identity']={'status':'conflict','sources':[dict(file='x',location='L1',value='wrong',kind='model_reported')]}
        self.assertIn('PROVENANCE_VALUE_MISSING',self.codes(self.run_case(mutate)))

    def test_old_defects_return_errors_instead_of_crash(self):
        for mutate in [lambda m,q:q[0].update(id=[]),lambda m,q:q[0].update(evidence=None),lambda m,q:m['execution'].update(provider=123),lambda m,q:q[0]['evidence'][0].pop('quote')]:
            self.assertTrue(self.run_case(mutate)['errors'])

    def test_bad_calendar_date_sha_version_and_scores(self):
        for mutate in [lambda m,q:m.update(date='2026-02-30'),lambda m,q:m.update(source_sha256='not-a-hash'),lambda m,q:m.update(contract_version='1.0.1'),lambda m,q:q[0]['scores'].update(clarity=0),lambda m,q:q[0]['scores'].update(clarity=True),lambda m,q:q[0]['scores'].update(clarity=6)]:
            self.assertTrue(self.run_case(mutate)['errors'])

    def test_unknown_field_cannot_silently_hide_misspelling(self):
        self.assertIn('UNKNOWN_FIELD',self.codes(self.run_case(lambda m,q:q[0]['evidence'][0].update(quote_typo='verbatim'))))

    def test_bad_json_encoding_and_root_containers(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);m,q=sample()
            for raw in [b'{',b'\xff',b'[]',b'null',b'{"x":1,"x":2}',b'{"x":NaN}',b'['*2000+b']'*2000]:
                write(root,m,q);(root/'metadata.json').write_bytes(raw)
                r=validate(root,root/'source.md');self.assertTrue(r['errors'])
                self.assertTrue(all('file' in x and 'path' in x for x in r['issues']))

    def test_invalid_roots_and_nested_json_values_never_crash(self):
        rng=random.Random(102)
        values=[None,True,[],{},0,1.5,'',{'nested':[None]}]
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for _ in range(160):
                m,q=sample();value=copy.deepcopy(rng.choice(values)); target=rng.randrange(8)
                if target==0:m=value
                elif target==1:q=value
                elif target==2:q[0]=value
                elif target==3:q[0]['anchor']=value
                elif target==4:q[0]['evidence']=value
                elif target==5:q[0]['evidence'][0]=value
                elif target==6:m['execution']=value
                else:q[0]['scores']=value
                write(root,m,q)
                r=validate(root,root/'source.md')
                json.dumps(r,allow_nan=False)

    def test_cli_errors_and_source_not_tested_exit_codes_and_read_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);m,q=sample();write(root,m,q)
            before={p.name:p.read_bytes() for p in root.iterdir()}
            for source,code in [(None,2),(str(root/'missing'),2),(str(root/'source.md'),0)]:
                args=[sys.executable,'-B',str(SCRIPTS/'validate_output.py'),str(root)]
                if source:args.extend(['--source',source])
                p=subprocess.run(args,capture_output=True,encoding='utf8')
                self.assertEqual(p.returncode,code,p.stderr)
                json.loads(p.stdout)
            self.assertEqual(before,{p.name:p.read_bytes() for p in root.iterdir()})
            (root/'questions.json').write_text('[{"id":[]}]',encoding='utf8')
            p=subprocess.run([sys.executable,'-B',str(SCRIPTS/'validate_output.py'),str(root)],capture_output=True,encoding='utf8')
            self.assertEqual(p.returncode,1,p.stderr)
            self.assertTrue(json.loads(p.stdout)['errors'])

    def test_batch_cli_detects_reused_run_id(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); a=root/'a';b=root/'b';a.mkdir();b.mkdir()
            m,q=sample();write(a,m,q);write(b,m,q)
            p=subprocess.run([sys.executable,'-B',str(SCRIPTS/'validate_output.py'),str(a),str(b),'--source',str(a/'source.md')],capture_output=True,encoding='utf8')
            self.assertEqual(p.returncode,1,p.stderr)
            r=json.loads(p.stdout)
            self.assertIn('DUPLICATE_RUN_ID',self.codes(r['runs'][1]))

    def test_cli_utf8_json_even_with_ascii_process_default(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);m,q=sample();q[0]['id']='题目😀';write(root,m,q)
            env=dict(os.environ,PYTHONIOENCODING='ascii')
            p=subprocess.run([sys.executable,'-B',str(SCRIPTS/'validate_output.py'),str(root),'--source',str(root/'source.md')],env=env,capture_output=True,encoding='utf8')
            self.assertEqual(p.returncode,0,p.stderr)
            self.assertEqual(json.loads(p.stdout)['citations'][0]['question_id'],'题目😀')

    def test_unpaired_unicode_surrogate_is_reported_without_output_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);m,q=sample();write(root,m,q)
            q[0]['id']='\ud800'
            (root/'questions.json').write_text(json.dumps(q,ensure_ascii=True),encoding='utf8')
            p=subprocess.run([sys.executable,'-B',str(SCRIPTS/'validate_output.py'),str(root),'--source',str(root/'source.md')],capture_output=True,encoding='utf8')
            self.assertEqual(p.returncode,1,p.stderr)
            self.assertIn('UNICODE',self.codes(json.loads(p.stdout)))

    def test_duplicate_time_cannot_take_text_from_another_role(self):
        source='- 🧑‍💼 (1s) 问题\n- 🙋 (2s) 原文 A，B\n- ⚙️ (2s) 系统状态\n'
        def mutate(m,q):
            m['source_sha256']=hashlib.sha256(source.encode('utf8')).hexdigest()
            q[0]['evidence'][0].update(speaker='system',speaker_source='system')
        r=self.run_case(mutate,source=source)
        self.assertIn('CROSS_EVENT_MATCH',self.codes(r))
        self.assertEqual(r['verbatim_passed'],0)

    def test_nonfinite_json_number_is_type_error_and_safe_to_serialize(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);m,q=sample();write(root,m,q)
            raw=(root/'questions.json').read_text(encoding='utf8').replace('"timestamp_seconds": 2','"timestamp_seconds": 1e999')
            (root/'questions.json').write_text(raw,encoding='utf8')
            r=validate(root,root/'source.md')
            self.assertIn('TYPE',self.codes(r))
            json.dumps(r,allow_nan=False)

    def test_nonfinite_id_nested_values_and_numeric_underflow_do_not_crash_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);m,q=sample();write(root,m,q)
            original=(root/'questions.json').read_text(encoding='utf8')
            for raw in [original.replace('"Q001"','1e999'),original.replace('"Q001"','{"bad":1e999}'),original.replace('"timestamp_seconds": 2','"timestamp_seconds": 1e-999')]:
                (root/'questions.json').write_text(raw,encoding='utf8')
                proc=subprocess.run([sys.executable,'-B',str(SCRIPTS/'validate_output.py'),str(root),'--source',str(root/'source.md')],capture_output=True,encoding='utf8')
                self.assertEqual(proc.returncode,1,proc.stderr)
                self.assertTrue(json.loads(proc.stdout)['errors'])

    def test_optional_object_fields_are_checked(self):
        optional=[
            ('model_identity',{'status':'unknown','sources':[dict(file='x',location='L1',value='v',kind='host_reported')]}),
            ('counts',{'interviewer_questions':1,'followups':0,'candidate_questions':0,'coding_events':0}),
        ]
        for field,value in optional:
            for bad in [None,[],True,'wrong']:
                r=self.run_case(lambda m,q:m.update({field:bad}))
                self.assertTrue(r['errors'],(field,bad))
        def base(m,q):
            m['model_identity']=copy.deepcopy(optional[0][1])
        for group,keys in [('identity',['status','sources']),('source',['file','location','value','kind'])]:
            for key in keys:
                for mode in ['missing','type']:
                    def mutate(m,q,g=group,k=key,mode=mode):
                        base(m,q);obj=m['model_identity'] if g=='identity' else m['model_identity']['sources'][0]
                        if mode=='missing':obj.pop(k)
                        else:obj[k]=False
                    self.assertTrue(self.run_case(mutate)['errors'],(group,key,mode))
        for key in ['status','timestamp_seconds']:
            for mode in ['missing','type']:
                def mutate(m,q,k=key,mode=mode):
                    q[0]['dialogue_correction']={'status':'corrected_in_interview','timestamp_seconds':3}
                    if mode=='missing':q[0]['dialogue_correction'].pop(k)
                    else:q[0]['dialogue_correction'][k]=[]
                self.assertTrue(self.run_case(mutate)['errors'])

    def test_deep_parent_chain_is_iterative(self):
        def mutate(m,q):
            q[0]['anchor']['kind']='other'
            for n in range(1,1200):
                child=copy.deepcopy(q[0]);child['id']=f'Q{n+1:04}'
                child['anchor']['parent_id']=q[-1]['id'];q.append(child)
        r=self.run_case(mutate)
        self.assertEqual(r['errors'],[])

    def test_missing_artifacts_and_unreadable_source_are_located(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);m,q=sample();write(root,m,q)
            (root/'review.md').unlink()
            r=validate(root,root)
            self.assertIn('READ_MARKDOWN',self.codes(r))
            self.assertEqual(r['citation_check'],'NOT_TESTED')
            self.assertEqual(r['verbatim_passed'],0)


# Independent field inventory: every required field is individually removed and
# assigned the wrong JSON type. These exercise public validate(), not checker internals.
FIELD_GROUPS = {
 'metadata': ('session_id date source_file source_sha256 role limitations contract_version run_id execution'.split(), lambda m,q:m),
 'execution': (list(EXECUTION),lambda m,q:m['execution']),
 'question': ('id timestamp_seconds question answer category evidence scores gap_types confidence verification_status suggested_answer anchor'.split(),lambda m,q:q[0]),
 'anchor': ('start_seconds end_seconds speaker_source kind parent_id'.split(),lambda m,q:q[0]['anchor']),
 'evidence': ('timestamp_seconds speaker quote quote_type speaker_source speaker_interpreted attribution_uncertain'.split(),lambda m,q:q[0]['evidence'][0]),
 'scores': (list(DIMENSIONS),lambda m,q:q[0]['scores']),
}


def mutation_test(group,key,mode):
    def test(self):
        fields,find=FIELD_GROUPS[group]
        def mutate(m,q):
            target=find(m,q)
            if mode=='missing':target.pop(key)
            else:
                current=target[key]
                target[key]=[] if isinstance(current,(str,int,float,bool)) or current is None else 'wrong-type'
        result=self.run_case(mutate)
        self.assertTrue(result['errors'],(group,key,mode))
        self.assertTrue(any(x['path'].endswith('.'+key) for x in result['issues'] if x['severity']=='ERROR'),(group,key,result))
    return test


for group,(fields,_) in FIELD_GROUPS.items():
    for key in fields:
        for mode in ['missing','wrong_type']:
            setattr(ContractTests,f'test_{mode}_{group}_{key}',mutation_test(group,key,mode))


class SchemaSubsetTests(unittest.TestCase):
    def test_every_schema_keyword_is_implemented(self):
        schema=json.loads((SCRIPTS.parent/'references/output-schema.json').read_text(encoding='utf8'))
        supported={'$schema','title','$defs','$ref','type','required','properties','additionalProperties','items','enum','minLength','pattern','minimum','maximum','minItems'}
        def visit(node):
            self.assertFalse(set(node)-supported)
            for key,child in node.items():
                if key in ['$defs','properties']:
                    for definition in child.values():visit(definition)
                elif key=='items':visit(child)
        visit(schema)


if __name__=='__main__':
    unittest.main()
