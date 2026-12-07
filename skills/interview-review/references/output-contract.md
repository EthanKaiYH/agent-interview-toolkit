# Interview Review Output Contract v1.0.2

This patch changes output validation and provenance, not the evaluation rubric. User-reviewed source bytes, wording and original speaker labels are authoritative. Interpretations must never silently replace them. Preserve all historical reports. The machine definitions are in [output-schema.json](output-schema.json); the standard-library checker implements precisely the schema keywords used there.

## Required artifacts and strict JSON

A session contains nonempty UTF-8 `review.md`, `questions.json`, `action-plan.md`, `metadata.json`. JSON may have a UTF-8 BOM. Duplicate object keys, NaN/Infinity, malformed JSON, invalid encoding, wrong containers and unknown fields produce located errors. Put optional legacy extras in an `extensions` object on metadata/questions, rather than misspelling reserved fields. The validator never repairs data.

## metadata.json

Required fields:

| Field | Type and meaning |
| --- | --- |
| session_id | Nonblank string; interview/session identity, not execution identity |
| date | Real YYYY-MM-DD calendar date of the session; not a fabricated execution timestamp |
| source_file | Nonblank recorded source path; validation uses explicit --source, never silently opens a stale historical path |
| source_sha256 | 64 lowercase hexadecimal characters; hash of original source bytes including BOM/newlines |
| role | Nonblank string or null if unknown |
| limitations | Array of nonblank strings; empty allowed |
| contract_version | Exactly "1.0.2" for a new output/adaptation; never relabel an immutable legacy artifact |
| run_id | Nonblank string, unique per actual execution; batch validation detects duplicate supplied run IDs. Lifetime uniqueness outside the supplied batch remains the producer's responsibility |
| execution | Object containing all seven fields below; each value nonblank string or null |

execution requires `model_reported`, `model_user_confirmed`, `provider`, `host`, `skill_version`, `prompt_sha256`, `input_sha256`. The last two, when nonnull, must be lowercase SHA256 strings. Unknown historical host/model configuration/prompt bytes/full input serialization stay null, with missing provenance described in limitations. `input_sha256` refers to a documented exact input serialization, not automatically to the transcript alone. Never hash the current prompt to backfill an old run, invent a timestamp, infer host/provider from model names, or present a migration run ID as a recovered historical execution ID. The generating skill version is separate from the output contract version.

Optional `model_identity` is required when the two nonnull model labels differ. It contains required `status` (`consistent|conflict|unknown`) and nonempty `sources` array; optional nonblank `note`. Each source requires nonblank `file`, `location`, `value` and `kind` (`model_reported|user_confirmed|host_reported`). Keep the exact reported and confirmed execution values among these records. Do not merge host/Agent identity with the underlying model. Different labels always produce a warning; `consistent` requires an explicit comparison note (e.g. manually established name variants), never automatic normalization. An explicit conflict stays a warning and preserves all original sources. Provenance records are recorded claims; the validator does not independently prove host/model configuration.

Optional `counts` contains only nonnegative integers named `interviewer_questions`, `followups`, `candidate_questions`, `coding_events`, `unpaired_questions`. The first four count their separate anchor.kind categories and are checked against this array. Do not call the array length interviewer_questions. `unpaired_questions` has no deterministic derivation from paired evidence; its semantics remain NOT_TESTED and require explicit manual review.

## questions.json

Nonempty array. Every question requires:

| Field | Type |
| --- | --- |
| id | Nonblank string, unique within this run |
| timestamp_seconds | Finite nonnegative number (booleans are not numbers here) |
| question | Nonblank string; may be a clearly identified summary, not necessarily an original quote |
| answer | String; empty allowed when no answer is observed |
| category | technical, project, behavioral, product, coding, logistics, or other |
| evidence | Nonempty array of evidence objects described below |
| scores | Object with all five dimensions technical_correctness, completeness, relevance, clarity, evidence; each finite number 1–5 or null, using the unchanged rubric |
| gap_types | Array of knowledge_gap, expression_gap, evidence_gap, time_management_gap, transcription_uncertain; empty allowed |
| confidence | high, medium, or low; interpretation confidence, not source-code verification |
| verification_status | verified, contradicted, unverified, or not_applicable; describes external factual verification |
| suggested_answer | Nonblank string or null; hypothetical improvement, not observed experience |
| anchor | Required object below |

anchor requires `start_seconds` (finite nonnegative number equal to timestamp_seconds), `end_seconds` (finite nonnegative number or null), `speaker_source` (interviewer|candidate|system|unknown), `kind` (interviewer_question|followup|candidate_question|coding_event|other), and `parent_id` (nonblank string or null). Unknown end times remain null; do not manufacture them from the next subtitle.

The anchor must exist at the same original source time and role when source is available. Root interviewer_question requires null parent_id. Followup requires an existing parent in this run and interviewer source role. Candidate_question requires candidate source role. Other/coding events may have parents. Every nonnull parent must exist, cannot refer to self, and must form an acyclic chain. Child start cannot precede parent start; if a parent has an explicitly bounded **chain window**, child start/end must lie inside it. A parent's end is not automatically the end of a single spoken question; use null where chain boundaries are unknown. Cross-run alignment uses original timestamps and question chains, not Q-number equality. Splitting legacy merged questions requires reviewed lineage, not guessed parent assignments or rescores.

Each evidence object requires:

| Field | Type and meaning |
| --- | --- |
| timestamp_seconds | Finite nonnegative original subtitle start time |
| speaker | interviewer, candidate, system, unknown; legacy alias, must equal speaker_source |
| speaker_source | Same role enumeration; preserves the original source label via the deterministic emoji-to-role mapping |
| speaker_interpreted | Nonblank string or null; separate optional interpretation, never a replacement source label |
| attribution_uncertain | Boolean; must be true if a nonnull interpreted label differs from the original role |
| quote | Nonblank string; original evidence or explicitly non-verbatim representation |
| quote_type | verbatim, redacted, or paraphrase |

`verbatim` requires a literal continuous substring on **one and the same original event** with identical time and source speaker. No normalization of case, punctuation, whitespace or terminology. Repeated timestamps retain every source row; never combine the text from one row and speaker from another. Native ellipses can be literal; editorial omission is not a wildcard.

`redacted` is privacy removal with an explicit marker such as `〔姓名已隐去〕`, `[REDACTED]`, `<redacted>` and at least one retained original segment. Retained segments must match in order on a single event at the same time and source speaker. Arbitrary paraphrase or marker-only text is not a validated redaction. `paraphrase` is explicitly nonliteral; its timestamp and source role still must exist, but its semantic faithfulness is NOT_TESTED. Editorially shortened quotations may be paraphrase or multiple separate verbatim evidence items; do not label them privacy redactions. Neither redacted nor paraphrase increments verbatim_passed, even if its text happens to be literal.

Optional `dialogue_correction` requires status="corrected_in_interview" and finite nonnegative timestamp_seconds, which must exist in the supplied source. It records a dialogue event, not proof of external product/code falsity. Missing external evidence means unverified. Optional `interpretation` is a nonblank string explicitly stating the inference. External verification quality and scoring correctness require separate review; this tool does not certify them.

## Markdown, knowledge and acceptance boundaries

Review must separate source observations, interpretations, external verification and hypotheses. Substantive claims cite question ID plus timestamp (prefer an explicit evidence index). Action items link question IDs, an exercise and an observable success criterion. Quote examples and hypothetical numbers must never be described as past achievements. No observed demo means absence of demo evidence, not proof no code existed. Never automatically correct a user-reviewed source.

The validator checks that Markdown files exist, decode and are nonempty. Markdown semantic attribution, completeness of prose citations and action-plan quality remain explicitly NOT_TESTED; exit 0 is not an end-to-end interview-review quality certification. Do not claim the tool automatically checks the semantic content of arbitrary Markdown.

Do not update knowledge without the user's separate confirmation, overwrite historical records, change the scoring rubric or invoke unrelated systems. A contract patch grants no permission for installation or client synchronization.

## Validation result and exits

Every issue reports `file`, JSON `path` or source line, `code`, `severity`, and message. `errors`/`warnings` strings are retained for caller compatibility. Source hash, parse reliability, citation results and declaration-aware counts are separate fields.

- ERROR / status FAIL / exit 1: missing required fields or wrong types, malformed input, invalid chains, source hash mismatch, source speaker mismatch, bad redaction, unmatched declared verbatim, or unreadable/missing required artifacts.
- WARNING / exit 0 if no ERROR: unknown execution provenance kept null, model label differences/conflicts, non-verbatim evidence, duplicate source timestamps. Counts and source status remain explicit.
- NOT_TESTED / exit 2 if no ERROR: source omitted, unreadable, empty or unsupported. `source_check=UNKNOWN` when no source bytes; a hash MATCH on unsupported text does not make citation_check PASS. No source means verbatim_passed=0. NOT_TESTED semantic scopes stay visible even when mechanical checks succeed.

`citation_check` covers structural evidence matching, not external truth. `verbatim_passed` requires declared verbatim, same-event text/role match, correct original hash and no local citation error. With non-verbatim items, their semantic truth remains NOT_TESTED even when their anchors are structurally sound. `status` summarizes the mechanical gate; separate semantic NOT_TESTED fields must be retained.

For multiple folders the CLI also detects duplicate run_id values in the supplied batch. It cannot prove lifetime uniqueness against runs that were not supplied.

## Legacy data

Outputs from earlier contracts may fail validation under the current schema. Treat those errors as compatibility findings. This validator reports errors and never migrates them. Keep self-reports and user-confirmed values separate, unknown historical metadata null, and original scoring and raw source unchanged.
