# Agent Interview Toolkit

Five independently usable Agent Skills for technical interview preparation, requirements clarification, coding practice and evidence-based learning. EthanKai developed and iterated the workflows with AI assistance while preparing for interviews and studying code. The toolkit makes the practice steps, evidence and handoffs explicit.

[简体中文](README.zh-CN.md) · [Synthetic examples](examples/synthetic-sessions.md) · [Changelog](CHANGELOG.md)

| Skill | Use it when | Typical output | Source version |
| --- | --- | --- | --- |
| [Technical Competency Auditor (TCA)](skills/technical-competency-auditor/SKILL.md) | You need to explain and verify your understanding of a codebase | Source-backed knowledge points, assessment and retest evidence | 1.0.2-flow.4 |
| [Interview Review (IR)](skills/interview-review/SKILL.md) | You have a timestamped interview transcript to review | Four review artifacts, citation checks and practice actions | 1.0.2 |
| [Requirement Clarification Coach (RCC)](skills/requirement-clarification-coach/SKILL.md) | You want to clarify an underspecified business or Agent application problem | A sealed simulation, a frozen requirements handoff and a later debrief | 1.4 |
| [Interview Code Tracing (ICT)](skills/interview-code-tracing/SKILL.md) | You want to trace short Python and SQLite examples by hand | A first-answer review, variations and optional local archive | 1.0.0 (source snapshot unversioned) |
| [Interview Vibe Coding (IVC)](skills/interview-vibe-coding/SKILL.md) | You need to plan and verify an AI-permitted timed coding task | A timed task sheet and evidence per acceptance item | 1.0.0 (source snapshot unversioned) |

## Use a single skill

1. Extract a single-skill archive or choose one directory under `skills/`. Copy the entire named directory, including its resources, into your host’s skill discovery path. Repo-scoped examples are `.agents/skills/` for Codex, `.claude/skills/` for Claude Code and `.github/skills/` for GitHub Copilot. Follow the documentation for the specific surface and restart or reload if required.
2. Invoke the skill by its folder name, or ask a file-reading agent to load the supplied `SKILL.md` directly. Give it the input and a scope for reading, execution and writes. Windows Python commands use `python`. On a host with a `python3` launcher, use that launcher.
3. Keep private inputs and outputs in a separate local workspace. Install Python 3.10+ for IR/ICT helpers and Python 3.10+ with PyYAML for RCC validators. SQLite tracing uses Python’s bundled SQLite or a SQLite runner. TCA and IVC use agent file and execution tools as their workflow requires.

See [Codex skill documentation](https://developers.openai.com/codex/skills), [Claude Code skill documentation](https://code.claude.com/docs/en/skills) and [GitHub Copilot skill documentation](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills).

## Use skills together

- Select an evidence-linked IR action and bring it to TCA with the relevant code or to ICT as a tracing topic. TCA can also supply a topic for manual follow-up practice. Carry over only the evidence needed for the exercise.
- In RCC training, confirm and freeze the requirements. Give IVC the two handoff files and the confirmed pre-development decision excerpt. Keep the hidden card and scoring material in the RCC session. Start from an empty project directory. Bring the execution evidence back to RCC for the debrief. The user controls each handoff.
- ICT also runs on its own with a built-in bank of synthetic Python/SQLite exercises. Its default mock presents five questions together and debriefs after submission.

## Compatibility and limits

The candidate uses the [Agent Skills format](https://agentskills.io/specification). Windows/Python helper tests and manual skill loading in Codex provide candidate evidence. Native discovery and end-to-end behavior depend on the host, permissions and tool access. See the [compatibility guide](docs/compatibility.md) for the scope checked.

IR consumes transcripts. Strict evidence verification covers the supplied dialect, and unsupported sources can return `NOT_TESTED`. It has no audio transcription engine. RCC requires a host that can write the hidden card without revealing its content during the exercise. TCA vault sync is optional and authorized per user setup. IVC execution requires explicit user authorization and the assignment’s permission to use AI. Real hiring exercises follow the organizer’s rules. Most skill instructions are in Chinese.

## License, attribution and contributions

This is a review candidate. [MIT](LICENSE) applies to materials the maintainer can license. The IR citation matcher is included under MIT based on its verified local development history. See [third-party notices](THIRD_PARTY_NOTICES.md). The documented references include the Agent Skills format and RCC’s scenario-design reference, [τ²-bench](https://github.com/sierra-research/tau2-bench). IR’s [citation matcher provenance](skills/interview-review/references/citation-engine-provenance.md) documents its development-workspace origin. These references do not grant reuse rights to the toolkit.

Maintainer display name EthanKai · [GitHub profile](https://github.com/EthanKaiYH). For review feedback, include the skill, host and a reproducible synthetic example. Keep real transcripts, candidate information and employer material out of contributions. Use the [changelog](CHANGELOG.md) for candidate and source version details.
