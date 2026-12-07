import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from verify_citations import (audit, audit_markdown, audit_questions, check_evidence,
                              load_source, ordered_segments, parse_source, REDACTION)


class CitationTests(unittest.TestCase):
    def source(self, text='- 🙋 (1.1s) **回答：** 原文 A，B……C\n- 🧑‍💼 (2s) 问题'):
        return parse_source(text)

    def evidence(self, **changes):
        item = dict(timestamp_seconds=1.1, speaker='candidate', speaker_source='candidate',
                    speaker_interpreted=None, attribution_uncertain=False, quote='原文 A，B', quote_type='verbatim')
        item.update(changes)
        return item

    def check(self, source=None, **changes):
        return check_evidence(self.evidence(**changes), source or self.source(), '$[0].evidence[0]')

    def codes(self, result):
        return {i['code'] for i in result['issues']}

    def test_exact_unicode_substring(self):
        self.assertEqual(self.check()['status'], 'PASS')

    def test_markdown_payload_preserved(self):
        self.assertEqual(self.source()['events'][0]['text'], '**回答：** 原文 A，B……C')

    def test_punctuation_whitespace_case_are_not_normalized(self):
        for quote in ('原文 A,B', '原文  A，B', '原文 a，B'):
            with self.subTest(quote=quote):
                self.assertIn('UNMATCHED_VERBATIM', self.codes(self.check(quote=quote)))

    def test_identical_timestamp_required(self):
        self.assertIn('TIMESTAMP_ABSENT', self.codes(self.check(timestamp_seconds=1.100001)))

    def test_quote_at_different_time_does_not_pass(self):
        self.assertIn('UNMATCHED_VERBATIM', self.codes(self.check(timestamp_seconds=2, speaker_source='interviewer')))

    def test_wrong_source_speaker(self):
        result = self.check(speaker_source='unknown')
        self.assertEqual(result['literal_check'], 'PASS')
        self.assertIn('SOURCE_SPEAKER_MISMATCH', self.codes(result))

    def test_interpretation_does_not_overwrite_source(self):
        result = self.check(speaker_interpreted='interviewer', attribution_uncertain=True)
        self.assertEqual(result['status'], 'PASS')

    def test_duplicate_timestamp_keeps_both_speakers(self):
        source = self.source('- 🙋 (1.1s) 原文 A，B\n- ⚙️ (1.1s) 需要人工确认')
        result = self.check(source)
        self.assertEqual(result['matched_lines'], [1])
        self.assertIn('DUPLICATE_TIMESTAMP', self.codes(result))
        self.assertEqual(len(source['events']), 2)

    def test_duplicate_time_cannot_cross_match_speaker_and_text(self):
        source = self.source('- 🙋 (1.1s) 原文 A，B\n- ⚙️ (1.1s) 需要人工确认')
        result = self.check(source, speaker='system', speaker_source='system')
        self.assertIn('CROSS_EVENT_MATCH', self.codes(result))
        self.assertEqual(result['status'], 'FAIL')

    def test_redacted_retained_segments_not_literal_pass(self):
        source = self.source('- 🙋 (1.1s) 我是某人，是学生')
        result = self.check(source, quote='我是〔姓名已隐去〕，是学生', quote_type='redacted')
        self.assertEqual(result['redaction_segments_check'], 'PASS')
        self.assertEqual(result['literal_check'], 'FAIL')
        self.assertEqual(result['status'], 'WARNING')

    def test_bad_redaction_is_failure(self):
        self.assertIn('UNMATCHED_REDACTION', self.codes(self.check(quote='错〔姓名已隐去〕', quote_type='redacted')))

    def test_marker_only_does_not_pass(self):
        self.assertFalse(ordered_segments('〔姓名已隐去〕', 'anything', REDACTION))

    def test_unmarked_redaction(self):
        result = self.check(quote='〔姓名已隐去〕', quote_type=None)
        self.assertIn('UNMARKED_REDACTION', self.codes(result))
        self.assertEqual(result['redaction_segments_check'], 'FAIL')

    def test_paraphrase_does_not_pretend_literal(self):
        result = self.check(quote='这是一个概括', quote_type='paraphrase')
        self.assertEqual(result['status'], 'WARNING')
        self.assertEqual(result['literal_check'], 'FAIL')

    def test_legacy_literal_retains_unknown_type(self):
        e = dict(timestamp_seconds=1.1, speaker='candidate', quote='原文 A，B')
        result = check_evidence(e, self.source(), '$[0].evidence[0]')
        self.assertEqual(result['literal_check'], 'PASS')
        self.assertIsNone(result['quote_type'])
        self.assertEqual(result['status'], 'WARNING')

    def test_native_ellipsis_is_exact(self):
        self.assertEqual(self.check(quote='B……C')['status'], 'PASS')

    def test_editorial_omission_not_treated_as_wildcard(self):
        result = self.check(quote='原文……C')
        self.assertIn('UNMATCHED_VERBATIM', self.codes(result))
        self.assertIn('OMISSION_OR_NATIVE_ELLIPSIS_UNRESOLVED', self.codes(result))
        self.assertEqual(result['omission_segments_check'], 'PASS')

    def test_source_precision_loss_rejected(self):
        self.assertFalse(self.source('- 🙋 (0.100000000000000001s) text')['reliable'])

    def test_invalid_numeric_values(self):
        for value in (True, -1, '1.1', None, float('nan'), float('inf')):
            with self.subTest(value=value):
                self.assertIn('BAD_CITATION', self.codes(self.check(timestamp_seconds=value)))

    def test_empty_or_nonstring_quote(self):
        for quote in ('', ' ', None, []):
            self.assertIn('BAD_CITATION', self.codes(self.check(quote=quote)))

    def test_malformed_evidence_object(self):
        result = check_evidence([], self.source(), '$[0].evidence[0]')
        self.assertEqual(result['status'], 'FAIL')

    def test_bad_optional_types(self):
        self.assertIn('BAD_ATTRIBUTION_TYPE', self.codes(self.check(attribution_uncertain='yes')))
        self.assertIn('BAD_INTERPRETED_TYPE', self.codes(self.check(speaker_interpreted=[])))

    def test_unknown_speaker_and_bad_time_reject_source(self):
        for text in ('- 👽 (1s) hello', '- 🙋 (oops) hello', '- 🙋 (1:00) hello'):
            self.assertFalse(parse_source(text)['reliable'])

    def test_partial_parse_disables_all_success_claims(self):
        source = self.source('- 🙋 (1.1s) 原文 A，B\n- 🙋 (bad) missing')
        result = self.check(source)
        self.assertFalse(source['reliable'])
        self.assertEqual(result['literal_check'], 'NOT_TESTED')
        self.assertEqual(result['status'], 'NOT_TESTED')

    def test_continuation_body_rejected(self):
        self.assertFalse(self.source('- 🙋 (1.1s) text\ncontinued text')['reliable'])

    def test_header_appendix_and_annotation_are_not_dialogue(self):
        source = self.source('# Header\n> 673 fragments\n时长信息格式为开始点。\n- 🙋 (1.1s) text\n- 🔧 (人工注释)\n| 1 | 99s | text |')
        self.assertTrue(source['reliable'])
        self.assertEqual(len(source['events']), 1)

    def test_empty_source_and_missing_source(self):
        self.assertFalse(parse_source('')['reliable'])
        self.assertFalse(load_source(None)['reliable'])
        self.assertFalse(load_source('does-not-exist.md')['reliable'])

    def test_bad_json_and_root_types(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'q.json'
            for text in ('{', '{}', '[NaN]', '[Infinity]'):
                path.write_text(text, encoding='utf8')
                self.assertEqual(audit_questions(path, self.source())['status'], 'FAIL')

    def test_duplicate_ids_detected_but_scoped_per_run(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'q.json'
            q = dict(id='Q001', evidence=[self.evidence()])
            path.write_text(json.dumps([q, q]), encoding='utf8')
            self.assertTrue(audit_questions(path, self.source())['issues'])
            path.write_text(json.dumps([q]), encoding='utf8')
            self.assertEqual(audit_questions(path, self.source())['status'], 'PASS')
            self.assertEqual(audit_questions(path, self.source())['status'], 'PASS')

    def test_invalid_question_shapes_do_not_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'q.json'
            for data in ([None], [dict(id=[], evidence=[])], [dict(id='Q1', evidence={})]):
                path.write_text(json.dumps(data), encoding='utf8')
                self.assertEqual(audit_questions(path, self.source())['status'], 'FAIL')

    def test_markdown_is_inventory_not_auto_approval(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'review.md'
            path.write_text('1.1s「原文 A，B」\n练习：“概括”', encoding='utf8')
            result = audit_markdown(path, self.source())
            self.assertEqual(len(result['quoted_spans']), 2)
            self.assertEqual(result['quoted_spans'][0]['literal_source_lines_anywhere'], [1])
            self.assertEqual(result['status'], 'NOT_TESTED')

    def test_cli_is_read_only_including_bom_crlf_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.md'
            source.write_bytes(('\ufeff- 🙋 (1.1s) 原文 A，B\r\n').encode('utf8'))
            q = root / 'questions.json'
            q.write_text(json.dumps([dict(id='Q001', evidence=[self.evidence()])]), encoding='utf8')
            before = {p.name: p.read_bytes() for p in root.iterdir()}
            proc = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve().parents[1] / 'scripts' / 'verify_citations.py'),
                                   '--source', str(source), str(root)], capture_output=True, encoding='utf8')
            self.assertEqual(proc.returncode, 0, proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(result['source']['sha256'], hashlib.sha256(before['source.md']).hexdigest())
            self.assertEqual(result['structured_evidence_status'], 'PASS')
            self.assertEqual(before, {p.name: p.read_bytes() for p in root.iterdir()})

    def test_cli_bad_source_exit_is_not_tested(self):
        with tempfile.TemporaryDirectory() as directory:
            proc = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve().parents[1] / 'scripts' / 'verify_citations.py'),
                                   '--source', str(Path(directory)/'missing'), directory],
                                  capture_output=True, encoding='utf8')
            self.assertEqual(proc.returncode, 2)
            self.assertFalse(json.loads(proc.stdout)['source']['reliable'])


if __name__ == '__main__':
    unittest.main()
