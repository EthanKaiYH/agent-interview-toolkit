# Citation engine provenance

`scripts/verify_citations.py` comes from the audited `regression/verify_citations.py` from the Interview Review development workspace. This package reuses its matching logic and escapes non-ASCII characters in CLI JSON output for compatibility with Windows pipes. It reads its inputs and uses Python's standard library.

Its original tests are retained in `tests/test_citation_engine.py`; only the import and subprocess script paths were adapted to the packaged directory structure.

`scripts/validate_output.py` imports `load_source`, `check_evidence`, `number`, `REDACTION`, and `ordered_segments`. It adds the v1.0.2 schema boundary, graph validation, provenance checks and declaration-aware counting. It does not reimplement timestamp/quote/speaker matching. Do not edit the old regression source to patch this package.

The engine's `literal_check` is an observational substring diagnostic and can be PASS even for a declared paraphrase. The v1.0.2 validator's `verbatim_passed` counts only explicit `quote_type=verbatim`, same-event text and source speaker matches, correct source hash, and no local citation errors. Redacted and paraphrase never increment it.

Supported source format is the timestamped Jianying Markdown dialect (`- 🙋 (1.0s) text`, interviewer and system equivalents). Unknown dialogue lines, unsupported continuation text, empty or missing source, and unsupported timestamp precision produce NOT_TESTED. Source lines and duplicate timestamp events are retained. Broader transcript formats require a tested adapter before claiming citation acceptance.

## Development provenance

The original Codex development record contains the November 15, 2026 creation patch and subsequent fixes. Replaying both patches reproduces the frozen matcher byte for byte. The toolkit preserves that matching logic and changes only JSON output escaping. The matcher is covered by the bundled MIT license.
