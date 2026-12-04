---
name: peer-coworkers
description: 无头调用独立 CLI（codex / agy / cursor）做只读审查、调研或边界清楚的独立实现，并做 Git 树事后审计。
---

# Peer Coworkers

主代理负责实现、集成、裁决和验收。Peer 默认只读，优先审查方案、代码 diff 和测试证据。派工时给出相关文件或 diff 及验收条件，要求仅报告现实可达、值得本轮修改的具体缺陷与证据，并将非阻断建议分开列出。模型与分工见 [模型选型](references/model-selection.md)。

在仓库根目录用 `python3 scripts/install-skill.py [--dest PATH]` 安装。默认目录为 `${CODEX_HOME:-$HOME/.codex}/skills/peer-coworkers`。

```bash
P=scripts/cowork.py   # 从技能目录运行。使用 --dest 时指向该目录下的 scripts/cowork.py
python3 "$P" doctor
python3 "$P" start --cwd "$PWD" --profile codex --model gpt-6.2-sol --effort xhigh --task-file review.md [--name label]
python3 "$P" wait --run "$RUN" [--timeout 120]
python3 "$P" send --run "$RUN" --file reply.md
python3 "$P" log --run "$RUN" [--tail 50]
python3 "$P" diff --run "$RUN" [--round 1]
python3 "$P" stop --run "$RUN"
```

## 规则与边界

- **主代理裁决与防过度防御**。Peer 只提供证据与风险，**没有一票否决权**；严禁把“刷到所有 Peer 回复 `APPROVED`”作为完成条件。主代理须独立甄别：必修真实缺陷（编译失败、签名错配、功能回归、核心逻辑错），直接驳回或记档过度防御建议（脱离物理量纲的极值防护、需多重巧合的极窄时间缝隙、与本轮无关的基线旧问题、以及为堵纸面反例而引入复杂新状态机的方案）。同一改动审查原则上不超过 **2 轮**（初审修真缺陷 + 1 次复核即由主代理拍板收口），禁止多轮无限拉锯。

- **只读派工**省略 `--write`。Codex 使用 OS 只读沙箱（`read-only-sandbox`），Cursor 使用 `--mode plan`（`plan-readonly`），AGY 的只读范围靠提示词声明（`advisory-readonly`）。适合独立交付的实现任务才加可重复的 `--write PATH`，明确写入范围和验收条件。可写任务的 `mode` 为 `workspace-write`。
- **执行参数**。Codex 默认用标准速度，`start --fast` 显式请求 Fast，后续 `send` 沿用该设置。每轮实际传入的 prompt 最多 120 KiB（UTF-8）。超长上下文请放在文件中，并在任务里给出路径。
- **运行目录与写锁**。默认运行目录是 `/tmp/peer-coworkers-$(id -u)/runs`。`PEER_RUNS_DIR` 可指定工作区之外、归当前用户所有的目录。写锁固定在 `/tmp/peer-coworkers-$(id -u)/locks`，同一工作区同时最多一个可写任务，只读任务不限。
- **停止与诊断**。`stop` 核对 PID 后给 `_runner` 发 `SIGTERM`。由 `_runner` 给 CLI 子进程组发 `SIGTERM`，最多等 5 秒，必要时发 `SIGKILL` 并再等最多 1 秒，然后解析日志、封存审计、保存结果并释放锁。约 7 秒后若 runner 仍占锁，`stop` 对其发 `SIGKILL` 兜底。主动停止的轮次显示 `killed`，可查看已记录的会话、转录和审计。CLI stdout 在 `round-N.log`，stderr 在 `round-N.err`，runner 异常栈在 `runner-N.err`。`wait` 在非 `done` 状态附上非空 stderr 文件尾部。
- **交付约定**。工具在 `task.md` 末尾要求最终回复以 `DONE/PARTIAL/BLOCKED/QUESTION` 开头。`result-N.md` 包含最终回复，短于 200 字时提示查看 `transcript-N.md`。
- **审计范围**。用临时 index 和运行目录内的对象库存快照，可检测预脏文件的再次修改。已封存的轮次直接比较起止快照，空闲时 `diff` 默认比较首轮开始和末轮结束。运行中的 `wait` 返回状态和日志，需比对实时树时显式调用 `diff`。审计用于发现合作型 agent 意外越界，对抗性 agent 可以规避。盲区包括 `.gitignore` 忽略的文件、`.git/` 内部的任意改动、工作区外、子模块内部，以及 Git filter 或 LFS 转换前的原始内容。

参考清理命令会尝试获取每个运行锁，再删除默认目录下超过 30 天的空闲运行记录。

```bash
find "/tmp/peer-coworkers-$(id -u)/runs" -mindepth 1 -maxdepth 1 -type d -mtime +30 -exec sh -c 'flock -n "$1/run.lock" rm -rf -- "$1"' sh {} \;
```
