# Peer Coworkers

Run bounded coding, research, testing, and review tasks through headless `codex`, `agy`, and `cursor` CLIs, with per-workspace write locking and Git tree auditing.

Requires Linux/WSL, Python 3.9+ (standard library only), and Git.

## Install

```bash
python3 scripts/install-skill.py
python3 "${CODEX_HOME:-$HOME/.codex}/skills/peer-coworkers/scripts/cowork.py" doctor
```

By default the installer replaces the skill under `${CODEX_HOME:-$HOME/.codex}/skills/peer-coworkers`. Pass `--dest PATH` to install to a different directory. The package includes `LICENSE` and `NOTICE`.

## Commands

Run with `python3 skills/peer-coworkers/scripts/cowork.py`.

| Command | Behavior |
| --- | --- |
| `doctor` | Report each CLI's executable and whether its version probe succeeds |
| `start --cwd D --profile P [--model M] [--effort E] [--fast] --task-file F [--write P]... [--name N] [--timeout S]` | Launch a worker in the background and return its execution `mode` |
| `wait --run R [--timeout S]` | Wait for `run.lock` to release and return result, transcript, and the latest round's audit. If the wait expires, return the running status and log information |
| `send --run R --file F` | Resume the recorded session in the next round |
| `log --run R [--tail N]` | Show recent assistant and tool output from `round-N.log` |
| `diff --run R [--round N]` | Report changed files, `outside_write_paths`, and HEAD, branch, and index changes |
| `stop --run R` | Verify the runner PID and send it `SIGTERM`. The runner sends `SIGTERM` to the CLI process group and waits up to 5 seconds. If needed, it sends `SIGKILL` and waits up to 1 more second for the group to exit. It then saves the round and releases its locks. If the runner still holds the lock after about 7 seconds, `stop` falls back to `SIGKILL` on the runner |

## Execution and audit

- **Speed and prompts.** `--fast` requests the Codex Fast service tier for the session, including follow-ups. Codex defaults to standard speed. The final UTF-8 prompt for each round may be up to 120 KiB.
- **Read-only modes.** Omit `--write` to use the Codex OS read-only sandbox (`read-only-sandbox`), Cursor `--mode plan` (`plan-readonly`), or AGY's advisory read-only prompt (`advisory-readonly`). Repeat `--write PATH` to request writable execution (`workspace-write`) and declare paths for the audit.
- **Run storage and locking.** Runs default to `/tmp/peer-coworkers-$(id -u)/runs`. Set `PEER_RUNS_DIR` to a directory outside the Git worktree that you own. All writable runs for a worktree share the lock under `/tmp/peer-coworkers-$(id -u)/locks`, regardless of the run directory.
- **Logs and status.** Each round stores CLI stdout in `round-N.log`, CLI stderr in `round-N.err`, and runner tracebacks in `runner-N.err`. When the round status is other than `done`, `wait` includes tails from nonempty stderr files. A stopped round is reported as `killed` with its recorded session, transcript, exit code, and audit when available.
- **Snapshots and limits.** The audit uses a temporary index and a run-local object store. Completed rounds compare their sealed start and end snapshots. Without `--round`, `diff` compares the first start with the last sealed end when idle. Explicit `diff` can inspect the live tree while a round runs. The audit catches accidental scope violations by cooperative agents. Ignored files, arbitrary changes inside `.git/`, paths outside the worktree, submodule contents, and file contents transformed by Git filters or LFS are outside its guarantees. An adversarial agent can evade this audit.

To remove default run directories older than 30 days, run the following. The command checks each run lock.

```bash
find "/tmp/peer-coworkers-$(id -u)/runs" -mindepth 1 -maxdepth 1 -type d -mtime +30 -exec sh -c 'flock -n "$1/run.lock" rm -rf -- "$1"' sh {} \;
```

See the [skill guide](skills/peer-coworkers/SKILL.md), [model selection](skills/peer-coworkers/references/model-selection.md), and [contribution rules](CONTRIBUTING.md). [MIT license](LICENSE) · [Workflow attribution](NOTICE)
