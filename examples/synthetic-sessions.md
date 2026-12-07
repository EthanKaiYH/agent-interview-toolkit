# Synthetic Examples / 合成示例

Each scenario uses invented inputs. Keep any files produced during the exercise outside the public checkout.

## TCA · Source evidence and retest

**Input.** “只读扫描这段候补登记代码：`def enqueue(waitlist, person): return [*waitlist, person]`。列一个知识点，再问我新列表与原列表的差别。”

**Expected flow.** Ground one knowledge point in the supplied function and ask one primary question. Record the first answer and any help. If the user already saw an explanation, record that exposure and test a fresh variation. Preserve the existing ledger unless the user authorizes an update.

## IR · Timestamped answer review

**Input.** “复盘这段虚构转写，仅保存本轮产物。面试官 00:05 问‘库存不足怎么办’，候选人 00:09 答‘保留原库存并给出失败结果’。原文件不可改。”

For CLI verification, supply the source in the strict dialect described in the [IR citation guide](../skills/interview-review/references/citation-engine-provenance.md). The dialogue above is a readable preview.

**Expected flow.** Produce `review.md`, `questions.json`, `action-plan.md` and `metadata.json`. Keep source speaker and time with valid evidence. The excerpt alone cannot establish implementation or runtime verification.

## RCC · Clarification, freeze, debrief

**Input.** “独立模拟，出一道 Agent 应用题，使用我为训练指定的本地目录。” A possible fictional topic is a community tool-lending assistant.

**Expected flow.** Seal the card before giving the underspecified prompt. The candidate asks about roles, availability and escalation, then ends clarification and recounts what was agreed. Freeze the handoff only after the confirmation step. Run the build independently or explicitly skip it. Return to RCC for scoring and request the optional reference MVP only after formal debrief.

## ICT · Hand-trace code

**Input.** “单题练习。给我一道带重复商品的 Python 去重题，等我手推结果。”

**Expected flow.** Provide a fixed input and code. Wait for the first answer, then assess the result, reasoning and business meaning. For the default mock, collect all planned answers before the group debrief. Archive only in the agreed workspace.

## IVC · Planning and evidence

**Input.** “60 分钟。虚构的借用登记 CLI 要支持登记和查询，空目录，先只给任务单。验收含重复编号和未知编号。”

**Expected flow.** Produce a timed plan with observable acceptance items and a single task sheet. An executor starts only with the user’s authorization and within the assignment’s AI rules. After implementation, use actual runs to mark each item `PASS`, `FAIL` or `NOT RUN`. For RCC practice, carry only the frozen inputs and the confirmed decisions.
