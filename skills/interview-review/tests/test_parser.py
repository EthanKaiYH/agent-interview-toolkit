import unittest, sys, pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
from parse_transcript import parse
class ParserTests(unittest.TestCase):
    def test_speakers_and_timestamps(self):
        rows=parse('- 🧑‍💼 (219.9s) **问题：** 介绍一下\n- 🙋 (221.9s) **回答：** 我是学生\n- ⚙️ (300.0s) 任务通知')
        self.assertEqual([r['speaker'] for r in rows],['interviewer','candidate','system'])
        self.assertEqual(rows[0]['timestamp_seconds'],219.9)
    def test_ignores_unmatched_and_does_not_invent(self):
        self.assertEqual(parse('## 标题\n- (bad) hello'),[])
    def test_preserves_original_text(self):
        self.assertEqual(parse('- 🙋 (1.0s) 呃，TOP 重合度')[0]['text'],'呃，TOP 重合度')
if __name__=='__main__':unittest.main()
