# Agent Interview Toolkit

五个可独立使用的 Agent Skill，覆盖技术面试准备、需求澄清、编码训练和基于证据的学习。EthanKai 在求职和技术学习中，结合 AI 辅助设计、反复练习与验收形成了这些工作流。

[English](README.md) · [合成示例](examples/synthetic-sessions.md) · [版本记录](CHANGELOG.md)

| Skill | 何时使用 | 输入 → 产出 | 源版本 |
| --- | --- | --- | --- |
| [技术能力审计员 TCA](skills/technical-competency-auditor/SKILL.md) | 学习项目源码、评估独立掌握程度 | 项目和作答 → 知识点、证据、缺口和复测记录 | 1.0.2-flow.4 |
| [面试复盘 IR](skills/interview-review/SKILL.md) | 有带时间戳的面试转写 | 转写 → 四件复盘产物、引用核验和练习计划 | 1.0.2 |
| [需求澄清教练 RCC](skills/requirement-clarification-coach/SKILL.md) | 从模糊业务题或 Agent 应用题练习追问和确认 | 题型与对话 → 封存业务卡、冻结交接及后续复盘 | 1.4 |
| [业务代码推演教练 ICT](skills/interview-code-tracing/SKILL.md) | 手推 Python 或 SQLite SQL 代码 | 题面与首答 → 判题、讲解、变式与可选归档 | 1.0.0（源快照未编号） |
| [面试 Vibe Coding IVC](skills/interview-vibe-coding/SKILL.md) | 规划允许 AI 辅助的限时题、验收当轮实现 | 题面与时间预算 → 执行任务单、逐项验收结果 | 1.0.0（源快照未编号） |

## 单独使用

1. 解压独立 ZIP 或从 `skills/` 中选择一个目录，完整保留目录名和内部资源。按宿主说明放入对应的项目级技能目录，例如 Codex 的 `.agents/skills/`、Claude Code 的 `.claude/skills/`、GitHub Copilot 的 `.github/skills/`。不同客户端的发现范围及重载方式可能不同。
2. 用目录名调用技能，或请具有文件读取能力的 Agent 显式加载 `SKILL.md`。提供输入，并说明 Agent 可以读取、执行和写入哪些范围。把私人材料与产物放在单独的本地工作目录。
3. IR、ICT 辅助脚本使用 Python 3.10+ 标准库。RCC 校验需要 Python 3.10+ 及 PyYAML。ICT 的 SQL 使用 SQLite；只提供 `python3` 的系统可把示例中的 `python` 替换为该启动器。TCA、IVC 所需文件和执行权限取决于使用场景。

## 可选组合

- IR 复盘后，可手动将带证据的知识缺口和相关代码交给 TCA，也可把业务读码错因带给 ICT。TCA 的知识点也可用作后续练习主题。
- RCC 确认并冻结需求后，由用户把两份 handoff 文件及已确认的开发前决策摘录交给 IVC。围绕冻结需求从空目录规划和实现，再把实际验收证据带回复盘。隐藏卡、访谈记录和评分留在 RCC 会话。
- ICT 可独立训练。默认模拟一次发五道题，交卷后统一复盘。

## 兼容性和限制

使用 [Agent Skills 规范](https://agentskills.io/specification)。候选副本的本地脚本及 Codex 手动加载证据见[兼容性说明](docs/compatibility.md)。实际自动发现、执行及存储权限因宿主而异。

IR 读取转写，没有音频转写引擎。严格引文校验支持特定格式，其他来源可能返回 `NOT_TESTED`。RCC 需要宿主能隐蔽封存业务卡。TCA 的 Obsidian 同步可按需配置。IVC 只在用户授权且题目允许时交给 AI 执行，实际招聘环节以主办方规则为准。

## 许可、归属和贡献

当前是本地发布评审候选，已采用 [MIT](LICENSE)，适用于维护者有权授权的内容。IR 引文校验器已通过本地开发历史核验，纳入 MIT 授权。见[第三方声明](THIRD_PARTY_NOTICES.md)。方法参考包括 Agent Skills 规范、RCC 场景设计参考的 [τ²-bench](https://github.com/sierra-research/tau2-bench)。IR 校验器的内部来源见[来源说明](skills/interview-review/references/citation-engine-provenance.md)。

作者展示名 EthanKai · [GitHub 主页](https://github.com/EthanKaiYH)。提交评审意见时请注明 Skill、客户端和复现方式，示例请使用合成数据。候选与各 Skill 的版本信息见[版本记录](CHANGELOG.md)。
