"""Read-only, standard-library citation audit. Never repairs or writes inputs.

CLI: python -B regression/verify_citations.py --source fixtures/transcript.md fixtures/R*
Exit: 0 PASS/WARNING, 1 evidence/data FAIL, 2 source NOT_TESTED.
Legacy missing quote_type stays unknown; an exact match does not invent provenance.
"""
import argparse
from collections import Counter
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
from pathlib import Path
import re


SPEAKERS = {"🧑‍💼": "interviewer", "🙋": "candidate", "⚙️": "system"}
ROLES = set(SPEAKERS.values()) | {"unknown"}
EVENT = re.compile(r"^\s*-\s*(🧑‍💼|🙋|⚙️)\s*\((\d+(?:\.\d+)?)s\)\s*(.*)$")
REDACTION = re.compile(r"〔[^〕]*(?:隐去|脱敏)[^〕]*〕|\[REDACTED\]|<redacted>", re.I)
ELLIPSIS = re.compile(r"…+|\.{3,}")
QUOTED = re.compile(r'「([^「」\n]+)」|“([^“”\n]+)”|"([^"\n]+)"')
TIME = re.compile(r"(?<![\d.])\d+(?:\.\d+)?s\b")


def number(value):
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        return None
    try:
        result = Decimal(str(value))
        return result if result.is_finite() and result >= 0 else None
    except InvalidOperation:
        return None


def status(values):
    for candidate in ("FAIL", "NOT_TESTED", "WARNING"):
        if candidate in values:
            return candidate
    return "PASS"


def parse_source(text):
    """Strict adapter for this Markdown dialect; retain all duplicate events.

    Only explicit formatting/metadata lines are ignored. Unrecognized body text or
    malformed event lines invalidate the whole source audit, rather than silently
    dropping dialogue. Header prose before the first event is recorded as header.
    """
    events, ignored, errors = [], [], []
    for lineno, line in enumerate(text.splitlines(), 1):
        match = EVENT.fullmatch(line)
        if match:
            speaker, timestamp, raw = match.groups()
            stamp = Decimal(timestamp)
            if not math.isfinite(float(stamp)) or Decimal(str(float(stamp))) != stamp:
                errors.append({"line": lineno, "reason": "timestamp not exactly representable in supported event format"})
                continue
            events.append({"line": lineno, "timestamp_seconds": float(stamp),
                           "speaker": SPEAKERS[speaker], "speaker_label": speaker, "text": raw})
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", ">", "|")) or re.fullmatch(r"[-*_]{3,}", stripped):
            kind = "markdown_structure_or_header"
        elif stripped.startswith("- 🔧") and "s)" not in stripped:
            kind = "editor_annotation_not_dialogue"
        elif (re.search(r"\([^)]*s\)", line) or
              any(label in line for label in SPEAKERS) or stripped.startswith("-")):
            errors.append({"line": lineno, "reason": "unsupported or malformed dialogue line"})
            continue
        elif not events:
            kind = "header_prose"
        else:
            errors.append({"line": lineno, "reason": "unsupported body text or continuation"})
            continue
        ignored.append({"line": lineno, "kind": kind})
    if not events:
        errors.append({"line": None, "reason": "no timestamped dialogue parsed"})
    counts = Counter(e["timestamp_seconds"] for e in events)
    return {"reliable": not errors, "events": events, "ignored_lines": ignored, "errors": errors,
            "duplicate_timestamps": [{"timestamp_seconds": t, "lines": [e["line"] for e in events
                                      if e["timestamp_seconds"] == t]}
                                     for t, n in counts.items() if n > 1]}


def load_source(path):
    if path is None:
        return {"reliable": False, "events": [], "errors": [{"line": None, "reason": "source unavailable"}]}
    try:
        data = Path(path).read_bytes()
        parsed = parse_source(data.decode("utf-8-sig"))
        parsed.update(path=Path(path).as_posix(), sha256=hashlib.sha256(data).hexdigest())
        return parsed
    except (OSError, UnicodeError) as exc:
        return {"reliable": False, "events": [], "errors": [{"line": None, "reason": str(exc)}]}


def ordered_segments(quote, raw, marker):
    """Diagnostic only: explicit marker, nonempty retained spans, in order."""
    if not marker.search(quote):
        return False
    pieces = [p for p in marker.split(quote) if p]
    if not pieces:
        return False
    offset = 0
    for piece in pieces:
        found = raw.find(piece, offset)
        if found < 0:
            return False
        offset = found + len(piece)
    return True


def check_evidence(evidence, source, location, question_id=None):
    result = {"location": location, "question_id": question_id, "issues": []}

    def issue(code, level, detail, repair):
        result["issues"].append({"code": code, "status": level, "description": detail, "repair": repair})

    if not isinstance(evidence, dict):
        issue("BAD_EVIDENCE", "FAIL", "evidence must be an object", "在新副本中恢复对象结构；保留旧文件。")
        result["status"] = "FAIL"
        return result
    stamp, quote = number(evidence.get("timestamp_seconds")), evidence.get("quote")
    role = evidence.get("speaker_source", evidence.get("speaker"))
    result.update(timestamp_seconds=evidence.get("timestamp_seconds"), reported_speaker=role,
                  quote_type=evidence.get("quote_type"))
    qtype = evidence.get("quote_type")
    if qtype not in ("verbatim", "redacted", "paraphrase"):
        issue("QUOTE_TYPE_UNKNOWN", "WARNING", "quote_type missing or invalid; literal intent is unknown",
              "逐条确认类型；连续原文用 verbatim，隐私删除用 redacted，概括或拼接用 paraphrase 或拆为多条原文。")
    for key in ("speaker_source", "speaker_interpreted", "attribution_uncertain"):
        if key not in evidence:
            issue("LEGACY_FIELD_MISSING", "WARNING", "missing " + key,
                  "在迁移副本中保留原始说话人；将解读及不确定性放入独立字段，不从旧值盲填。")
    if ("attribution_uncertain" in evidence and not isinstance(evidence["attribution_uncertain"], bool)):
        issue("BAD_ATTRIBUTION_TYPE", "FAIL", "attribution_uncertain must be boolean", "在迁移副本中修正类型。")
    if ("speaker_interpreted" in evidence and evidence["speaker_interpreted"] is not None
            and not isinstance(evidence["speaker_interpreted"], str)):
        issue("BAD_INTERPRETED_TYPE", "FAIL", "speaker_interpreted must be string or null", "在迁移副本中修正类型。")
    if not isinstance(evidence.get("speaker"), str) or evidence.get("speaker") not in ROLES:
        issue("BAD_SPEAKER", "FAIL", "speaker missing or invalid", "根据字幕原标签填写，并另存解释。")
    if not isinstance(role, str) or role not in ROLES:
        issue("BAD_SOURCE_SPEAKER", "FAIL", "speaker_source invalid", "保留字幕原始标签。")
    if stamp is None or not isinstance(quote, str) or not quote.strip():
        issue("BAD_CITATION", "FAIL", "timestamp must be finite nonnegative number; quote must be nonempty string",
              "回原字幕重建引用，不用空字符串匹配或估计时间。")
        result["status"] = "FAIL"
        return result
    if not source.get("reliable"):
        result.update(timestamp_check="NOT_TESTED", literal_check="NOT_TESTED", speaker_check="NOT_TESTED",
                      same_event_check="NOT_TESTED", source_lines=[])
        issue("SOURCE_UNAVAILABLE_OR_UNSUPPORTED", "NOT_TESTED", "source absent or parser rejected part of source",
              "提供原字幕或扩充解析器并通过格式测试后重跑；不得宣称逐字核验成功。")
        result["status"] = status([x["status"] for x in result["issues"]])
        return result
    rows = [r for r in source["events"] if Decimal(str(r["timestamp_seconds"])) == stamp]
    literals = [r for r in rows if quote in r["text"]]
    speakers = [r for r in rows if r["speaker"] == role]
    combined = [r for r in literals if r["speaker"] == role]
    result.update(timestamp_check="PASS" if rows else "FAIL", literal_check="PASS" if literals else "FAIL",
                  speaker_check="PASS" if speakers else "FAIL", same_event_check="PASS" if combined else "FAIL",
                  source_lines=[r["line"] for r in rows], literal_lines=[r["line"] for r in literals],
                  source_speakers=sorted({r["speaker"] for r in rows}),
                  matched_lines=[r["line"] for r in combined])
    if not rows:
        issue("TIMESTAMP_ABSENT", "FAIL", "no source event at identical timestamp",
              "定位真实字幕开始时间；近似时间不能作为逐字核验通过。")
    if rows and not speakers:
        issue("SOURCE_SPEAKER_MISMATCH", "FAIL", "reported source speaker differs from original label",
              "speaker_source 保留原文标签；语义猜测写 speaker_interpreted/attribution_uncertain，禁止修改字幕。")
    if literals and speakers and not combined:
        issue("CROSS_EVENT_MATCH", "FAIL", "text and speaker exist on different events at the same timestamp",
              "同一原始事件必须同时满足文本和说话人，保留重复时间戳的行号。")
    if len(rows) > 1:
        issue("DUPLICATE_TIMESTAMP", "WARNING", "multiple source events; all source lines retained",
              "使用时间戳、原始说话人和行号共同定位，不按时间戳覆盖记录。")
    if rows and not literals:
        if qtype == "verbatim":
            issue("UNMATCHED_VERBATIM", "FAIL", "not a literal substring at identical timestamp",
                  "回字幕摘录连续原文；隐私删除标 redacted，概括标 paraphrase，不静默更改引文。")
        elif qtype == "redacted":
            ok = any(ordered_segments(quote, r["text"], REDACTION) for r in speakers)
            result["redaction_segments_check"] = "PASS" if ok else "FAIL"
            if not ok:
                issue("UNMATCHED_REDACTION", "FAIL", "explicit privacy marker/retained segments not verifiable",
                      "使用明确脱敏标记，逐段保留原文并人工复核，不能将任意改写当脱敏。")
        else:
            issue("NON_LITERAL_TEXT", "WARNING", "not a literal substring; no fuzzy acceptance performed",
                  "核对保留片段；标 paraphrase 或拆成独立带时间戳的 verbatim，不声称逐字通过。")
    if qtype in ("redacted", "paraphrase"):
        issue("DECLARED_NON_VERBATIM", "WARNING", "declared non-verbatim; semantic truth not checked",
              "保留类型；此项不计入逐字引用通过数，另行复核其含义。")
    if REDACTION.search(quote) and qtype != "redacted":
        result["redaction_segments_check"] = "PASS" if any(
            ordered_segments(quote, r["text"], REDACTION) for r in speakers) else "FAIL"
        issue("UNMARKED_REDACTION", "WARNING", "privacy marker present without quote_type=redacted",
              "迁移副本标 quote_type=redacted，并核对保留片段；不还原私人姓名。")
    if not literals and ELLIPSIS.search(quote):
        result["omission_segments_check"] = "PASS" if any(
            ordered_segments(quote, r["text"], ELLIPSIS) for r in speakers) else "FAIL"
        issue("OMISSION_OR_NATIVE_ELLIPSIS_UNRESOLVED", "WARNING", "ellipsis in non-literal quote; cannot infer omission intent",
              "区分原文省略号与人为删节；人为拼接可标 paraphrase 或拆成多条连续原文。")
    result["status"] = status([x["status"] for x in result["issues"]])
    return result


def reject_constant(value):
    raise ValueError("nonstandard JSON constant: " + value)


def audit_questions(path, source):
    result = {"file": Path(path).as_posix(), "issues": [], "evidence": []}
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"), parse_constant=reject_constant)
    except (OSError, UnicodeError, ValueError) as exc:
        result.update(status="FAIL", issues=[{"location": "$", "status": "FAIL", "description": str(exc),
                                             "repair": "在新副本中恢复合法 JSON；保留历史数据。"}])
        return result
    if not isinstance(data, list):
        result.update(status="FAIL", issues=[{"location": "$", "status": "FAIL", "description": "questions must be array",
                                             "repair": "在迁移副本中恢复数组结构。"}])
        return result
    seen = {}
    for i, question in enumerate(data):
        loc = f"$[{i}]"
        if not isinstance(question, dict):
            result["issues"].append({"location": loc, "status": "FAIL", "description": "question must be object",
                                     "repair": "在迁移副本中恢复对象结构。"})
            continue
        qid = question.get("id")
        if not isinstance(qid, str) or not qid or qid in seen:
            result["issues"].append({"location": loc + ".id", "status": "FAIL", "description": "missing/invalid/duplicate ID",
                                     "repair": "在本 run 内使用唯一 ID，跨 run 依时间戳和问题链关联。"})
        if isinstance(qid, str):
            seen[qid] = i
        evidence = question.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            result["issues"].append({"location": loc + ".evidence", "status": "FAIL", "description": "evidence must be nonempty array",
                                     "repair": "从原字幕重建证据，不使用空列表冒充已验证。"})
            continue
        for j, item in enumerate(evidence):
            result["evidence"].append(check_evidence(item, source, f"{loc}.evidence[{j}]", qid))
    result["questions"] = len(data)
    result["summary"] = dict(Counter(e["status"] for e in result["evidence"]))
    result["status"] = status([e["status"] for e in result["evidence"]] + [e["status"] for e in result["issues"]])
    return result


def audit_markdown(path, source):
    """Inventory, not an implicit Markdown semantic citation parser.

    Every supported quoted span and every seconds-token line is preserved with
    coordinates. Matching a span somewhere only assists manual triage; it NEVER
    proves its intended timestamp, speaker or evidence/exercise classification.
    JSON evidence is the authoritative automated citation inventory.
    """
    spans, timeline = [], []
    for lineno, line in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
        times = TIME.findall(line)
        if times:
            timeline.append({"location": f"L{lineno}", "tokens": times,
                             "status": "NOT_TESTED", "reason": "absolute anchors/ranges/durations require explicit classification"})
        for match in QUOTED.finditer(line):
            quote = next(g for g in match.groups() if g is not None)
            hits = [e["line"] for e in source.get("events", []) if quote in e["text"]] if source.get("reliable") else []
            spans.append({"location": f"L{lineno}:C{match.start()+1}", "times_on_line": times,
                          "literal_source_lines_anywhere": hits, "status": "NOT_TESTED",
                          "reason": "quote may be source/interpretation/exercise; no explicit timestamp+speaker+type binding",
                          "repair": "将真实原文引用绑定 questions.json 的 evidence 索引；练习和推断明确标记。"})
    return {"file": Path(path).as_posix(), "status": "NOT_TESTED", "quoted_spans": spans, "time_lines": timeline,
            "limitations": "Supports 「」, “”, straight double quotes. Unquoted claims, nested delimiters and semantic truth are not automatically validated."}


def audit(source_path, folders):
    source = load_source(source_path)
    output = {"source": {k: v for k, v in source.items() if k != "events"},
              "source_event_count": len(source["events"]), "runs": []}
    for folder in folders:
        folder = Path(folder)
        run = {"folder": folder.as_posix(), "questions": audit_questions(folder / "questions.json", source), "markdown": []}
        for name in ("review.md", "action-plan.md"):
            path = folder / name
            if path.exists():
                run["markdown"].append(audit_markdown(path, source))
        output["runs"].append(run)
    output["structured_evidence_status"] = status([r["questions"]["status"] for r in output["runs"]])
    output["markdown_status"] = "NOT_TESTED"
    output["status"] = status([output["structured_evidence_status"], output["markdown_status"],
                                "PASS" if source.get("reliable") else "NOT_TESTED"])
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+")
    parser.add_argument("--source")
    args = parser.parse_args()
    result = audit(args.source, args.folders)
    print(json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False))
    if not result["source"]["reliable"]:
        return 2
    return 1 if result["structured_evidence_status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
