# 模型选型

按任务、用户指定和当前 CLI 能力选模型，积极使用已有 agy/Cursor 额度。默认使用标准速度。Neon 与 Hydrogen 用 XHigh，具体模型与档位见下表。小型强耦合工作由主代理直接完成。模型参数仅作用于单个任务。

| 工作 | 默认模型 | 派工参数 |
| --- | --- | --- |
| 与负责调研的主代理商议方案 | Gemini 4 Hydrogen XHigh | `--profile agy --model gemini-4-hydrogen-xhigh` |
| 商议跨仓库迁移、复杂架构取舍等长链路方案 | Gemini 4 Neon XHigh 或 Gemini 4 Carbon High | `--profile agy --model gemini-4-neon-xhigh` 或 `--profile agy --model gemini-4-carbon-high` |
| 重要方案的独立意见 | Grok 4.7 High | `--profile cursor --model grok-4.7-high` |
| 方案存在实质分歧时参与讨论 | Claude Opus 5.5 High | `--profile agy --model claude-opus-5-5-high` |
| 按已明确的方案实现 | Gemini 4 Hydrogen XHigh | `--profile agy --model gemini-4-hydrogen-xhigh` |
| 已实现的代码检查 | Gemini 4 Hydrogen XHigh | `--profile agy --model gemini-4-hydrogen-xhigh` |
| 边界清楚的日常实现（可选） | Composer 2.5 | `--profile cursor --model composer-2.5` |

默认由 Hydrogen XHigh 与主代理商议。需要持续推理和权衡多项约束的长链路方案由 Neon 或 Carbon 参与商议。重要方案另请 Grok 基于原始要求、调研证据与候选方案独立提出意见，再比较分歧，必要时请 Opus，主代理裁决。实现交付已定方案、写入范围与验收条件，由主代理集成验收；不为凑模型额外派工。

调用前用 `agy models` / `cursor-agent models` 核对精确 ID，并在 `round-N.log` 的 init 事件核对实际模型；不根据后缀拼接参数。

- 轻量检索、资料整理可按需选用 `--profile agy --model gemini-3.8-flash-high`。
- Cursor 优先使用 Grok/Composer；同一模型换入口不算异构意见。`cursor-grok-4.6-xhigh` 仅显式备用，不静默替换用户指定模型。
- Fast 仅用户当次指定时启用；Flash 是模型系列。实际模型或速度无法核实时记录未知。

用途参考 [Cursor 官方说明](https://prod.cursor.com/help/models-and-usage/available-models)，不视为本地能力排名；目录列出不代表调用成功，验收以实际日志、产物和证据为准。
