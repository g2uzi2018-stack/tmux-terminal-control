"""Headless CLI profiles, command builders, and stream-json log parsers."""
import json, os, shutil, subprocess
from pathlib import Path

PROFILES = {'codex': ('codex',), 'agy': ('agy',), 'cursor': ('cursor-agent', 'agent')}

def resolve_executable(profile):
    if profile not in PROFILES:
        raise RuntimeError(f'unknown profile: {profile}')
    for name in PROFILES[profile]:
        found = shutil.which(name) or str(Path.home() / '.local' / 'bin' / name)
        if Path(found).is_file() and os.access(found, os.X_OK):
            return found
    return None

def doctor():
    out = []
    for name in PROFILES:
        exe = resolve_executable(name)
        available, version = False, None
        if exe:
            try:
                p = subprocess.run([exe, '--version'], capture_output=True, text=True, errors='replace', timeout=5)
                available = p.returncode == 0
                version = (p.stdout.strip() or p.stderr.strip()).partition('\n')[0][:200] or None
            except (OSError, subprocess.TimeoutExpired):
                pass
        out.append({'profile': name, 'executable': exe, 'available': available, 'version': version if available else None})
    return out

def mode(profile, writable):
    if writable:
        return 'workspace-write'
    return {'codex': 'read-only-sandbox', 'agy': 'advisory-readonly', 'cursor': 'plan-readonly'}[profile]

def build_command(profile, cwd, prompt, writable, model=None, effort=None, session_id=None, result_path=None, fast=False):
    if fast and profile != 'codex':
        raise RuntimeError('--fast is only supported for codex')
    exe = resolve_executable(profile)
    if not exe:
        raise RuntimeError(f'{profile} CLI executable not found')
    if profile == 'codex':
        tier = 'fast' if fast else 'default'
        cmd = [exe, 'exec', '-C', str(cwd), '-s', 'workspace-write' if writable else 'read-only', '-c', f'service_tier={tier}']
        cmd += (['-m', model] if model else []) + (['-c', f'model_reasoning_effort={effort}'] if effort else [])
        cmd += ['resume', session_id] if session_id else []
        return cmd + ['--json', '-o', str(result_path), '--', prompt]
    if profile == 'agy':
        cmd = [exe, '--sandbox', '--dangerously-skip-permissions', '--disable-slash-commands', '--output-format', 'stream-json']
        cmd += (['--model', model] if model else []) + (['--effort', effort] if effort else [])
        return cmd + (['--conversation', session_id] if session_id else []) + [f'--print={prompt}']
    if effort:
        if not model or '[' in model:
            raise RuntimeError('cursor --effort requires --model without bracket parameters')
        model = f'{model}[effort={effort}]'
    cmd = [exe, '-p', '--output-format', 'stream-json', '--sandbox', 'enabled', '--trust', '--workspace', str(cwd)]
    if not writable:
        cmd += ['--mode', 'plan']
    return cmd + (['--model', model] if model else []) + (['--resume', session_id] if session_id else []) + ['--', prompt]

def _dict(value):
    return value if isinstance(value, dict) else {}

def _text(value):
    return value if isinstance(value, str) else ''

def _iter_events(profile, log_path):
    log_path = Path(log_path)
    if not log_path.is_file():
        return
    for raw in log_path.read_text('utf-8', 'replace').split('\n'):
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            obj = None
        if not isinstance(obj, dict):
            yield ('info', f'[raw] {line}')
            continue
        kind = obj.get('type')
        if profile == 'codex':
            item = _dict(obj.get('item'))
            if kind == 'thread.started' and _text(obj.get('thread_id')):
                yield ('session', obj['thread_id'])
            elif kind == 'item.completed' and item.get('type') == 'agent_message':
                yield ('block', _text(item.get('text')))
            elif kind == 'item.completed' and item.get('type') == 'command_execution':
                yield ('info', f"[cmd exit={item.get('exit_code')}] {_text(item.get('command'))}")
            elif kind in ('error', 'turn.failed'):
                msg = _text(obj.get('message')) or _text(_dict(obj.get('error')).get('message'))
                yield ('info', f'[error] {msg}')
        elif profile == 'agy':
            ev, su, res = obj.get('event'), _dict(obj.get('step_update')), _dict(obj.get('result'))
            cid = _text(obj.get('conversation_id')) or _text(su.get('conversation_id')) or _text(res.get('conversation_id'))
            if cid:
                yield ('session', cid)
            if ev == 'init':
                yield ('info', f"[init] model={_dict(obj.get('init')).get('model')}")
            elif ev == 'step_update' and su.get('step_type') == 'agent_response':
                index = su.get('step_index', 0)
                if isinstance(index, (int, str)):
                    key = (isinstance(index, str), index)
                    yield ('delta', key, _text(su.get('text_delta')), su.get('state') == 'DONE')
            elif ev == 'step_update' and su.get('step_type') == 'tool' and su.get('state') == 'DONE':
                yield ('info', f"[tool] {su.get('tool_name')}")
            elif ev == 'result':
                if res.get('status') == 'SUCCESS':
                    yield ('fallback', _text(res.get('response')))
                yield ('info', f"[result] status={res.get('status')}")
        elif profile == 'cursor':
            if _text(obj.get('session_id')):
                yield ('session', obj['session_id'])
            if kind == 'system' and obj.get('subtype') == 'init':
                yield ('info', f"[init] model={obj.get('model')}")
            elif kind == 'assistant':
                parts = _dict(obj.get('message')).get('content')
                if isinstance(parts, list):
                    yield ('block', ''.join(_text(p.get('text')) for p in parts if isinstance(p, dict) and p.get('type') == 'text'))
            elif kind == 'tool_call' and obj.get('subtype') == 'completed':
                yield ('info', f"[tool] {next(iter(_dict(obj.get('tool_call'))), 'tool')}")
            elif kind == 'result':
                if not obj.get('is_error'):
                    yield ('fallback', _text(obj.get('result')))
                yield ('info', f"[result] is_error={obj.get('is_error')} duration_ms={obj.get('duration_ms')}")

def parse_log(profile, log_path):
    session_id, blocks, steps, fallback = None, [], {}, ''
    for ev in _iter_events(profile, log_path):
        if ev[0] == 'session':
            session_id = ev[1]
        elif ev[0] == 'block' and ev[1].strip():
            blocks.append(ev[1].strip())
        elif ev[0] == 'delta' and ev[2]:
            steps[ev[1]] = steps.get(ev[1], '') + ev[2]
        elif ev[0] == 'fallback' and ev[1].strip():
            fallback = ev[1].strip()
    if profile == 'agy':
        blocks = [steps[k].strip() for k in sorted(steps) if steps[k].strip()]
    last_text = fallback if profile == 'agy' and fallback else (blocks[-1] if blocks else fallback)
    return session_id, last_text, '\n\n'.join(blocks) or fallback

def format_log(profile, log_path, tail=50):
    lines, buf = [], {}
    for ev in _iter_events(profile, log_path):
        if ev[0] in ('info', 'block') and ev[1].strip():
            lines.append(ev[1].strip())
        elif ev[0] == 'delta':
            buf[ev[1]] = buf.get(ev[1], '') + ev[2]
            if ev[3] and buf[ev[1]].strip():
                lines.append(buf.pop(ev[1]).strip())
    lines.extend(buf[k].strip() for k in sorted(buf) if buf[k].strip())
    return '\n'.join(lines[-tail:] if tail > 0 else lines)
