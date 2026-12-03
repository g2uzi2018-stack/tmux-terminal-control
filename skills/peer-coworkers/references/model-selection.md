# 模型选型

按任务、用户指定和当前 CLI 能力选模型，优先充分使用 AGY Ultra 与 Codex Pro 额度。Codex 默认使用标准速度，仅在时间敏感或用户显式指定时加 `--fast`。小型强耦合工作由主代理直接完成，模型参数只作用于当前派工。

| 工作 | 默认模型 | 派工参数 |
| --- | --- | --- |
| 日常代码/diff 审查、改动复核与方案商议 | Gemini 4 Hydrogen XHigh | `--profile agy --model gemini-4-hydrogen-xhigh` |
| 边界清楚的独立实现、日常方案商议 | GPT-6.2-Sol XHigh | `--profile codex --model gpt-6.2-sol --effort xhigh` |
| 重要方案对抗审核、核心代码/安全深审 | GPT-6.2-Astra XHigh + Claude Opus 5.5 High | `--profile codex --model gpt-6.2-astra --effort xhigh`、`--profile agy --model claude-opus-5-5-high` |
| 跨仓库迁移、复杂架构等长链路方案 | Gemini 4 Neon XHigh | `--profile agy --model gemini-4-neon-xhigh` |
| 轻量检索和资料整理 | Gemini 4 Hydrogen Medium 或 Low | `--profile agy --model gemini-4-hydrogen-medium` 或 `--profile agy --model gemini-4-hydrogen-low` |
| ~~重要方案的独立意见（不再续费，停用）~~ | ~~Grok 4.7 High~~ | ~~`--profile cursor --model grok-4.7-high`~~ |

重要设计、核心改动与安全审查常态化使用 Astra 与 Opus 5.5 做异构双审：Astra 侧重依据原始要求、证据和候选方案寻找反例与失效条件，Opus 5.5 侧重独立深审架构、边界与安全风险；长链路方案默认请 Neon 参与，主代理负责最终裁决与集成验收。

- **按需升级与备选**：复杂棘手的实现可从 `gpt-6.2-sol` 升至 `gpt-6.2-astra --effort xhigh`；Neon 限流或不可用时以 `gemini-4-carbon-high` 备选；仅在明确追求极速轻量草筛时按需使用 `gpt-6-luna --effort max --fast`；Cursor 若仍在有效期内可按需用 `composer-2.5` 做边界清楚的极速小实现，~~Grok 系列（`grok-4.7-*`、`cursor-grok-4.6-xhigh`）已停用，不再主动派工~~。
- 同一模型换入口仍视为同一来源，不算异构意见；不静默替换用户指定的模型。

调用前用 `codex debug models`、`agy models` 或 `cursor-agent models` 核对模型 ID 和适用的推理档位。执行后看 `round-N.log` 中可用的模型信息，速度以服务端报告为准。无法核实的项记录为未知。
