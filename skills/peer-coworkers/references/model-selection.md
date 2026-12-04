# 模型选型

按任务、用户指定和当前 CLI 能力选模型。日常高频审查与独立实现优先使用充裕的 Codex 额度；AGY（Gemini / Claude）额度按需节省使用，聚焦异构复核与关键长链路节点。Codex 默认使用标准速度，仅在时间敏感或用户显式指定时加 `--fast`。小型强耦合工作由主代理直接完成，模型参数只作用于当前派工。

| 工作 | 默认模型 | 派工参数 |
| --- | --- | --- |
| 日常代码/diff 审查、方案商议、边界清楚的独立实现 | GPT-6.2-Sol XHigh | `--profile codex --model gpt-6.2-sol --effort xhigh` |
| 轻量检索、快速草筛与简单复核 | GPT-6.2-Sol Medium 或 GPT-6 Luna Max（Fast） | `--profile codex --model gpt-6.2-sol --effort medium` 或 `--profile codex --model gpt-6-luna --effort max --fast` |
| 异构复核（如 Codex 实现后的交叉验收） | Gemini 4 Hydrogen XHigh | `--profile agy --model gemini-4-hydrogen-xhigh` |
| 跨仓库迁移、复杂架构等长链路方案 | Gemini 4 Neon XHigh | `--profile agy --model gemini-4-neon-xhigh` |
| 核心改动上线前一次性深审、实质分歧复核 | Claude Opus 5.5 High | `--profile agy --model claude-opus-5-5-high` |
| ~~重要方案的独立意见（不再续费，停用）~~ | ~~Grok 4.7 High~~ | ~~`--profile cursor --model grok-4.7-high`~~ |

日常审查优先以 `GPT-6.2-Sol XHigh` 为主力（当主代理为 AGY 时同时具备异构性）；当 Codex 负责实现或需要第二模型家族交叉核验时，派 `Gemini 4 Hydrogen XHigh` 做单轮复核。`Claude Opus 5.5 High` 额度稀缺，仅用于核心定案或上线前的**单轮一次性把关**，严禁陪跑多轮拉锯。

- **按需显式指定（不进常态门禁）**：仅在明确需要排查疑难根因或极端并发问题时，显式选用 `gpt-6.2-astra --effort xhigh`；调用时须严格执行主代理裁决规则，过滤纸面反例与过度防御建议。
- **其他备选**：Neon 限流或不可用时以 `gemini-4-carbon-high` 备选；Cursor 若仍在有效期内可按需用 `composer-2.5` 做边界清楚的小实现，~~Grok 系列（`grok-4.7-*`、`cursor-grok-4.6-xhigh`）已停用，不再主动派工~~。
- 同一模型换入口仍视为同一来源，不算异构意见；不静默替换用户指定的模型。

调用前用 `codex debug models`、`agy models` 或 `cursor-agent models` 核对模型 ID 和适用的推理档位。执行后看 `round-N.log` 中可用的模型信息，速度以服务端报告为准。无法核实的项记录为未知。
