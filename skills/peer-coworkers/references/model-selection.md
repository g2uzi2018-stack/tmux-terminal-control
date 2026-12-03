# 模型选型

按任务、用户指定和当前 CLI 能力选模型，积极使用已有 agy/Cursor 额度。仅 GPT‑6 Luna Max 使用 Fast，其余派工使用标准速度。小型强耦合工作由主代理直接完成。模型参数仅作用于单个任务。

| 工作 | 默认模型 | 派工参数 |
| --- | --- | --- |
| 日常方案商议、审查代码和测试证据 | Gemini 4 Hydrogen XHigh 或 GPT‑6 Luna Max（Fast） | `--profile agy --model gemini-4-hydrogen-xhigh` 或 `--profile codex --model gpt-6-luna --effort max` |
| 商议跨仓库迁移、复杂架构取舍等长链路方案 | Gemini 4 Neon XHigh 或 Gemini 4 Carbon High | `--profile agy --model gemini-4-neon-xhigh` 或 `--profile agy --model gemini-4-carbon-high` |
| 重要方案的独立意见 | Grok 4.7 High | `--profile cursor --model grok-4.7-high` |
| 参与重要方案讨论、对候选方案做对抗审核 | GPT‑6 Sol XHigh | `--profile codex --model gpt-6-sol --effort xhigh` |
| 方案存在实质分歧时参与讨论 | Claude Opus 5.5 High | `--profile agy --model claude-opus-5-5-high` |
| 边界清楚的独立实现（按需） | Composer 2.5 | `--profile cursor --model composer-2.5` |

长链路方案由 Neon 或 Carbon 参与商议。重要方案可请 Sol 讨论和对抗审核，依据原始要求、调研证据和候选方案找反例与失效条件。风险高或存在实质分歧时，再请 Grok 或 Opus 独立复核，由主代理裁决。

确有独立交付价值时，也可让 Hydrogen 或 Luna 按已定方案实现。主代理负责集成验收。

调用前用 `codex debug models`、`agy models` 或 `cursor-agent models` 核对模型 ID 和适用的推理档位。执行后用 `round-N.log` 中可用的模型信息核对实际模型，速度以服务端报告为准。无法核实的项记录为未知。

- 轻量检索、资料整理可按需选用 `--profile agy --model gemini-3.8-flash-high`。
- Cursor 优先使用 Grok/Composer；同一模型换入口不算异构意见。`cursor-grok-4.6-xhigh` 仅显式备用，不静默替换用户指定模型。
- Codex 派工对 Luna Max 单次启用 Fast，其余 Codex 派工显式使用标准速度。Flash 是模型系列。

用途参考 [Cursor 官方说明](https://prod.cursor.com/help/models-and-usage/available-models)，不视为本地能力排名；目录列出不代表调用成功，验收以实际日志、产物和证据为准。
