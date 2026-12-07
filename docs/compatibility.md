# Compatibility

Candidate checks cover Windows with Python 3.12 and SQLite as bundled with Python. IR and ICT declare Python 3.10+ for their standard-library helpers. RCC validator tests use PyYAML. Exact lower-version, macOS and Linux runtime behavior remains unverified.

| Host | Candidate status | Scope |
| --- | --- | --- |
| Codex | Partial | Explicit file-loading exercises in Codex agent sessions. Native installation and discovery of the candidate are unverified. |
| Claude Code | Format documented, candidate unverified | Official loader documentation. Tool permissions and isolation need host tests. |
| GitHub Copilot | Format documented, candidate unverified | Official loader documentation. Check the applicable editor, CLI or cloud environment. |
| DeepSeek Harness | Partial historical evidence | IVC previously used a separate desktop execution session. The candidate ZIP and the full workflow on DSH remain unverified. |
| Zcode | Unverified candidate | Local installed historical TCA and RCC variants differ from this candidate. |
| WorkBuddy | Unverified candidate | Local installed historical variants differ. |
| Qoder | Unverified | No candidate installation or behavior run recorded. |
| 豆包工作 | Unverified | No candidate installation or behavior run recorded. |

A host with only text access can assist with planning and discussion. It cannot perform helper execution, sealed local simulations, persistent archives or code execution without the corresponding tools. An instruction-based handoff does not enforce filesystem access control.

See the [Agent Skills specification](https://agentskills.io/specification), [Codex](https://developers.openai.com/codex/skills), [Claude Code](https://code.claude.com/docs/en/skills) and [GitHub Copilot](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills).
