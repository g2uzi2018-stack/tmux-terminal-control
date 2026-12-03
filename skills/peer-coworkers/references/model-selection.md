# 模型选型

按任务、用户指定和当前 CLI 能力选模型，利用已有 agy 和 Cursor 额度。Codex 默认使用标准速度。快速轻量任务可选 GPT-6 Luna Max，并显式传 `--fast`。小型强耦合工作由主代理直接完成，模型参数只作用于当前派工。

| 工作 | 推荐模型 | 派工参数 |
| --- | --- | --- |
| 日常方案商议、边界清楚的独立实现 | GPT-6.2-Sol XHigh | `--profile codex --model gpt-6.2-sol --effort xhigh` |
| 重要方案讨论与对抗审核 | GPT-6.2-Astra XHigh | `--profile codex --model gpt-6.2-astra --effort xhigh` |
| 快速轻量派工（可选） | GPT-6 Luna Max | `--profile codex --model gpt-6-luna --effort max --fast` |
| 日常审查、测试证据复核与方案商议 | Gemini 4 Hydrogen XHigh | `--profile agy --model gemini-4-hydrogen-xhigh` |
| 跨仓库迁移、复杂架构等长链路方案 | Gemini 4 Neon XHigh 或 Gemini 4 Carbon High | `--profile agy --model gemini-4-neon-xhigh` 或 `--profile agy --model gemini-4-carbon-high` |
| 方案存在实质分歧时独立复核 | Claude Opus 5.5 High | `--profile agy --model claude-opus-5-5-high` |
| 轻量检索和资料整理 | Gemini 4 Hydrogen Low 或 Medium | `--profile agy --model gemini-4-hydrogen-low` 或 `--profile agy --model gemini-4-hydrogen-medium` |
| 重要方案的独立意见 | Grok 4.7 High | `--profile cursor --model grok-4.7-high`，按需选 `grok-4.7-xhigh` |
| 边界清楚的独立实现（Cursor 选项） | Composer 2.5 | `--profile cursor --model composer-2.5` |

重要方案请 Astra 依据原始要求、调研证据和候选方案寻找反例与失效条件。风险高或存在实质分歧时，可再请 Grok 或 Opus 独立复核。主代理负责裁决和集成验收。

Cursor 优先选 Grok 或 Composer。同一模型换入口仍视为同一来源。`cursor-grok-4.6-xhigh` 仅在显式指定时作备用。

调用前用 `codex debug models`、`agy models` 或 `cursor-agent models` 核对模型 ID 和适用的推理档位。执行后看 `round-N.log` 中可用的模型信息，速度以服务端报告为准。无法核实的项记录为未知。
