#!/usr/bin/env python3
"""Deterministic extractor for the user's timestamped Jianying Markdown style."""
import argparse, json, re, pathlib
LINE = re.compile(r'^\s*-\s*(?P<speaker>🧑‍💼|🙋|⚙️)\s*\((?P<time>\d+(?:\.\d+)?)s\)\s*(?P<text>.*)$')
SPEAKERS = {'🧑‍💼':'interviewer','🙋':'candidate','⚙️':'system'}
def parse(text):
    events=[]
    for number,line in enumerate(text.splitlines(),1):
        match=LINE.match(line)
        if match:
            d=match.groupdict()
            events.append({'line':number,'timestamp_seconds':float(d['time']),'speaker':SPEAKERS[d['speaker']],'text':d['text']})
    return events
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('input');ap.add_argument('-o','--output');args=ap.parse_args()
    events=parse(pathlib.Path(args.input).read_text(encoding='utf-8-sig'))
    result=json.dumps({'events':events,'count':len(events)},ensure_ascii=False,indent=2)
    if args.output:pathlib.Path(args.output).write_text(result,encoding='utf-8')
    else:print(result)
