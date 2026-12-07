# Interview Review v1.0.2

IR 根据带时间戳的面试转写生成 `review.md`、`questions.json`、`action-plan.md` 和 `metadata.json`。面试对话是原话证据，项目材料和运行结果用于单独核对外部事实。公开底稿附带空白能力档案，可为本地使用复制一份。

## 校验

在本 Skill 目录执行，使用 Python 3.10+。

```sh
python -B scripts/validate_output.py path/to/session --source path/to/transcript.md
python -B -m unittest discover -s tests -v
```

引用校验支持[剪映 Markdown 转写格式](references/citation-engine-provenance.md)。退出码 0 表示机械检查无错误，1 表示输入或契约错误，2 表示源转写缺失或格式未获支持。初步解析器可能跳过不支持的续行。逐字引文以带原始转写的严格校验为准。语义评价、外部事实和评分质量需要另行审查。完整字段约定见[输出契约](references/output-contract.md)。

## 来源

历史版本记录了 [noamseg/interview-coach-skill](https://github.com/noamseg/interview-coach-skill)、[Arush-Reddy/Interview-Coach](https://github.com/Arush-Reddy/Interview-Coach) 和 [youngphone2024/promotion-interview-review-skill](https://github.com/youngphone2024/promotion-interview-review-skill) 对设计的启发。引用校验脚本的沿用情况见[脚本来源说明](references/citation-engine-provenance.md)。
