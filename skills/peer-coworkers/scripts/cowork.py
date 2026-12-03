#!/usr/bin/env python3
"""Headless peer coworker runner with lock-derived state and git-tree audit."""
import argparse, fcntl, hashlib, json, os, re, shutil, signal, subprocess, sys, time, traceback, uuid
from contextlib import contextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
import audit, profiles

USER_ROOT = Path(f'/tmp/peer-coworkers-{os.getuid()}')

def _now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

def _private_dir(path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.parent == USER_ROOT and USER_ROOT.stat().st_uid != os.getuid():
        raise RuntimeError(f'directory must be owned by the current user: {USER_ROOT}')
    path.mkdir(exist_ok=True, mode=0o700)
    if path.stat().st_uid != os.getuid():
        raise RuntimeError(f'directory must be owned by the current user: {path}')
    return path

def _runs_root(cwd):
    root = Path(os.environ.get('PEER_RUNS_DIR') or USER_ROOT / 'runs').expanduser().resolve()
    if root == cwd or cwd in root.parents:
        raise RuntimeError('runs directory must be outside the workspace')
    return _private_dir(root)

def _save_run(run_dir, data):
    tmp = run_dir / f'.run.json.{os.getpid()}.tmp'
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    tmp.replace(run_dir / 'run.json')

def _read_run(run_dir):
    return json.loads((run_dir / 'run.json').read_text('utf-8'))

@contextmanager
def _lock(path, required=True):
    if path is None:
        yield None
        return
    with os.fdopen(os.open(path, os.O_CREAT | os.O_RDWR, 0o600), 'r+b') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if required and path.name == 'run.lock':
                raise RuntimeError('previous round is still running') from None
            if required:
                holder = lock.read().decode('utf-8', 'replace').strip()
                raise RuntimeError(f'workspace already locked by another writable run: {holder or "unknown"}') from None
            yield None
        else:
            yield lock.fileno()

def _is_running(run_dir):
    with _lock(run_dir / 'run.lock', required=False) as fd:
        return fd is None

def _wait_unlock(run_dir, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and _is_running(run_dir):
        time.sleep(0.05)
    return not _is_running(run_dir)

def _derive_status(run_dir, run, rnum, running):
    if running:
        return 'running'
    info = _round_info(run, rnum)
    if info.get('stopped') or 'exit_code' not in info:
        return 'killed'
    if info.get('timed_out'):
        return 'timed_out'
    result = run_dir / f'result-{rnum}.md'
    if info['exit_code'] == 0 and result.is_file() and result.read_text('utf-8', 'replace').strip():
        return 'done'
    return 'failed'

def _round_info(run, rnum):
    return run.get('rounds', {}).get(str(rnum), {})

def _command(run_dir, run, rnum, prompt):
    return profiles.build_command(
        run['profile'], run['cwd'], prompt, bool(run.get('write_paths')),
        model=run.get('model'), effort=run.get('effort'), fast=run.get('fast', False),
        session_id=run.get('session_id') if rnum > 1 else None, result_path=run_dir / f'result-{rnum}.md',
    )

def _spawn_runner(run_dir, run, rnum, fds):
    ready_r, ready_w = os.pipe()
    cmd = [sys.executable, str(Path(__file__).resolve()), '_runner', '--run', str(run_dir),
           '--round', str(rnum), '--ready-fd', str(ready_r)]
    with os.fdopen(ready_r, 'rb'), os.fdopen(ready_w, 'wb', buffering=0) as ready:
        with (run_dir / f'runner-{rnum}.err').open('wb') as errors:
            # A stop sent as soon as start returns must reach the installed handler.
            mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM})
            try:
                proc = subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=errors, pass_fds=(*fds, ready_r))
            finally:
                signal.pthread_sigmask(signal.SIG_SETMASK, mask)
        run.update(round=rnum, pgid=proc.pid)
        _save_run(run_dir, run)
        ready.write(b'1')
    return proc.pid

def _prompt_path(run_dir, rnum):
    return run_dir / ('task.md' if rnum == 1 else f'prompt-{rnum}.md')

def _launch_round(run_dir, run, rnum, prompt, run_fd):
    if len(prompt.encode('utf-8')) > 120 * 1024:
        raise RuntimeError('prompt exceeds 120 KiB in UTF-8')
    if '\0' in prompt:
        raise RuntimeError('prompt contains a NUL character')
    _command(run_dir, run, rnum, prompt)
    cwd, workspace_lock = Path(run['cwd']), None
    if run.get('write_paths'):
        key = hashlib.sha256(os.fsencode(cwd)).hexdigest()[:16]
        workspace_lock = _private_dir(USER_ROOT / 'locks') / f'{key}.lock'
    with _lock(workspace_lock) as ws_fd:
        if ws_fd is not None:
            os.ftruncate(ws_fd, 0)
            os.write(ws_fd, json.dumps({'run': str(run_dir), 'cwd': str(cwd), 'round': rnum}).encode())
        fds = (run_fd, ws_fd) if ws_fd is not None else (run_fd,)
        _prompt_path(run_dir, rnum).write_text(prompt, 'utf-8')
        run.setdefault('rounds', {})[str(rnum)] = {'started_at': _now(), 'start': audit.snapshot(run_dir, cwd)}
        pid = _spawn_runner(run_dir, run, rnum, fds)
    return {'run': str(run_dir), 'id': run['id'], 'round': rnum, 'pgid': pid, 'status': 'running'}

def cmd_start(args):
    cwd = args.cwd.expanduser().resolve(strict=True)
    if Path(audit.git(cwd, 'rev-parse', '--show-toplevel').strip()).resolve() != cwd:
        raise RuntimeError('cwd must be the Git worktree root')
    if args.timeout <= 0:
        raise RuntimeError('--timeout must be positive')
    if args.name and not re.fullmatch(r'[A-Za-z0-9_.-]+', args.name):
        raise RuntimeError('--name must contain only letters, digits, dots, underscores, or hyphens')
    body = args.task_file.expanduser().read_text('utf-8').strip()
    if not body:
        raise RuntimeError('task file is empty')
    paths = [audit.normalize_write_path(cwd, p) for p in args.write]
    scope = f'可写路径: {", ".join(paths)}。不要执行 git add/commit。' if paths else (
        '本任务为只读调研/审查：严禁修改、创建或删除工作区任何文件，也不要改 git 状态。')
    prompt = f'{body}\n\n---\n工作目录: {cwd}\n{scope}\n完整报告必须写在最终回复中，以 DONE/PARTIAL/BLOCKED/QUESTION 开头。\n'
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    run_id = '-'.join(filter(None, (stamp, args.name, uuid.uuid4().hex[:8])))
    run_dir = _runs_root(cwd) / run_id
    run = {'id': run_id, 'name': args.name, 'profile': args.profile, 'model': args.model, 'effort': args.effort,
           'cwd': str(cwd), 'write_paths': paths, 'timeout': args.timeout, 'session_id': None,
           'fast': args.fast, 'created_at': _now()}
    run_dir.mkdir(mode=0o700)
    try:
        with _lock(run_dir / 'run.lock') as fd:
            return {**_launch_round(run_dir, run, 1, prompt, fd), 'mode': profiles.mode(args.profile, bool(paths))}
    except Exception:
        shutil.rmtree(run_dir, ignore_errors=True)
        raise

def cmd_send(args):
    with _lock(args.run / 'run.lock') as fd:
        run = _read_run(args.run)
        if not run.get('session_id'):
            raise RuntimeError('missing session_id')
        msg = args.file.expanduser().read_text('utf-8').strip()
        if not msg:
            raise RuntimeError('message file is empty')
        return _launch_round(args.run, run, run['round'] + 1, msg + '\n', fd)

def _finish_group(proc):
    with suppress(ProcessLookupError):
        for sig, grace in ((signal.SIGTERM, 5), (signal.SIGKILL, 1)):
            os.killpg(proc.pid, sig)
            deadline = time.monotonic() + grace
            while time.monotonic() < deadline:
                proc.poll()
                os.killpg(proc.pid, 0)
                time.sleep(0.05)
    return proc.wait()

def cmd_runner(args):
    run_dir, rnum = args.run, args.round
    info, error = None, None
    stopped, timed_out, exit_code = False, False, -signal.SIGTERM

    def stop(_sig, _frame):
        nonlocal stopped
        stopped = True

    try:
        signal.signal(signal.SIGTERM, stop)
        with os.fdopen(args.ready_fd, 'rb') as ready:
            if not ready.read(1):
                return 1
        run = _read_run(run_dir)
        info = run['rounds'][str(rnum)]
        signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGTERM})
        cwd = Path(run['cwd'])
        log = run_dir / f'round-{rnum}.log'
        result = run_dir / f'result-{rnum}.md'
        try:
            if not stopped:
                cmd = _command(run_dir, run, rnum, _prompt_path(run_dir, rnum).read_text('utf-8'))
                with log.open('wb') as out, (run_dir / f'round-{rnum}.err').open('wb') as err:
                    proc = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                            start_new_session=True)
                    try:
                        deadline = time.monotonic() + run.get('timeout', 2700)
                        while not stopped and proc.poll() is None and time.monotonic() < deadline:
                            time.sleep(0.05)
                        timed_out = not stopped and proc.poll() is None
                    finally:
                        exit_code = _finish_group(proc)
            session_id, last_text, transcript = profiles.parse_log(run['profile'], log)
            if session_id:
                run['session_id'] = session_id
            if transcript:
                (run_dir / f'transcript-{rnum}.md').write_text(transcript + '\n', 'utf-8')
            if stopped or timed_out or exit_code:
                result.unlink(missing_ok=True)
            elif last_text and not (result.is_file() and result.read_text('utf-8', 'replace').strip()):
                result.write_text(last_text + '\n', 'utf-8')
        finally:
            info['end'] = audit.snapshot(run_dir, cwd)
    except Exception as exc:
        traceback.print_exc()
        error, exit_code = str(exc), -1
    finally:
        if info is not None:
            info.update(exit_code=exit_code, error=error, finished_at=_now(), timed_out=timed_out, stopped=stopped)
            _save_run(run_dir, run)
    return int(error is not None)

def _run_audit(run_dir, run, rnum):
    if rnum is None:
        base = _round_info(run, 1).get('start')
        if not base:
            raise RuntimeError('round 1 snapshot not found')
        end = None if _is_running(run_dir) else _round_info(run, run['round']).get('end')
        return audit.report(run_dir, run, base, end)
    info = _round_info(run, rnum)
    if 'start' not in info:
        raise RuntimeError(f'round {rnum} snapshot not found')
    return audit.report(run_dir, run, info['start'], info.get('end'))

def _tail(path):
    if path.is_file():
        with path.open('rb') as stream:
            stream.seek(max(0, path.stat().st_size - 8192))
            return '\n'.join(stream.read().decode('utf-8', 'replace').split('\n')[-30:]).strip()
    return ''

def cmd_wait(args):
    run_dir = args.run
    running = not _wait_unlock(run_dir, args.timeout)
    run = _read_run(run_dir)
    rnum = run['round']
    info = _round_info(run, rnum)
    status = _derive_status(run_dir, run, rnum, running)
    out = {'run': str(run_dir), 'id': run['id'], 'round': rnum, 'status': status,
           'profile': run['profile'], 'session_id': run.get('session_id'),
           'exit_code': None if running else info.get('exit_code')}
    transcript = run_dir / f'transcript-{rnum}.md'
    if transcript.is_file():
        out['transcript_path'] = str(transcript)
    if status == 'done':
        result = run_dir / f'result-{rnum}.md'
        body = result.read_text('utf-8', 'replace').strip()
        out.update(result_path=str(result), first_line=body.split('\n', 1)[0][:160])
        if len(body) < 200:
            out['hint'] = '完整内容见 transcript'
    else:
        log = run_dir / f'round-{rnum}.log'
        out.update(log_path=str(log), log_tail=_tail(log), timed_out=info.get('timed_out', False))
        tails = {name: tail for name in (f'round-{rnum}.err', f'runner-{rnum}.err') if (tail := _tail(run_dir / name))}
        if tails:
            out['err_tail'] = tails
    if status == 'running':
        return {**out, 'pgid': run.get('pgid')}
    if info.get('error') is not None:
        out['error'] = info['error']
    try:
        out['audit'] = _run_audit(run_dir, run, rnum)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        out['audit_error'] = str(exc)
    return out

def cmd_log(args):
    running, run = _is_running(args.run), _read_run(args.run)
    rnum = run['round']
    log = args.run / f'round-{rnum}.log'
    status = _derive_status(args.run, run, rnum, running)
    return {'run': str(args.run), 'round': rnum, 'status': status, 'log_path': str(log),
            'text': profiles.format_log(run['profile'], log, tail=args.tail)}

def cmd_diff(args):
    report = _run_audit(args.run, _read_run(args.run), args.round)
    return {'run': str(args.run), 'round': args.round if args.round is not None else 'all', **report}

def _is_runner(pid, run_dir):
    try:
        argv = Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
    except OSError:
        return False
    return b'_runner' in argv and os.fsencode(run_dir) in argv

def cmd_stop(args):
    run_dir = args.run
    running, run = _is_running(run_dir), _read_run(run_dir)
    rnum, pid, stopped = run['round'], run.get('pgid'), False
    if running and _is_runner(pid, run_dir):
        with suppress(ProcessLookupError):
            os.kill(pid, signal.SIGTERM)
            stopped = True
            if not _wait_unlock(run_dir, 7) and _is_runner(pid, run_dir):
                os.kill(pid, signal.SIGKILL)
                _wait_unlock(run_dir, 1)
    elif running and _is_running(run_dir):
        raise RuntimeError(f'PID {pid} does not match the runner for {run_dir}')
    running_now = _is_running(run_dir)
    current = _read_run(run_dir)
    still_running = running_now and current['round'] == rnum
    status = _derive_status(run_dir, current, rnum, still_running)
    return {'run': str(run_dir), 'stopped': stopped, 'status': status}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='cmd', required=True)
    sub.add_parser('doctor')
    start = sub.add_parser('start')
    for flag in ('--cwd', '--task-file'):
        start.add_argument(flag, required=True, type=Path)
    start.add_argument('--profile', choices=tuple(profiles.PROFILES), required=True)
    start.add_argument('--write', action='append', default=[])
    start.add_argument('--timeout', type=int, default=2700)
    start.add_argument('--fast', action='store_true')
    for flag in ('--model', '--effort', '--name'):
        start.add_argument(flag)
    handlers = {'start': cmd_start, 'wait': cmd_wait, 'send': cmd_send, 'log': cmd_log,
                'diff': cmd_diff, 'stop': cmd_stop, '_runner': cmd_runner}
    commands = {name: sub.add_parser(name) for name in handlers if name != 'start'}
    for command in commands.values():
        command.add_argument('--run', required=True, type=Path)
    commands['wait'].add_argument('--timeout', type=int, default=120)
    commands['send'].add_argument('--file', type=Path, required=True)
    commands['log'].add_argument('--tail', type=int, default=50)
    commands['diff'].add_argument('--round', type=int)
    for flag in ('--round', '--ready-fd'):
        commands['_runner'].add_argument(flag, required=True, type=int)
    args = parser.parse_args()
    if args.cmd == '_runner':
        return cmd_runner(args)
    try:
        if hasattr(args, 'run'):
            args.run = args.run.expanduser().resolve(strict=True)
        out = {'profiles': profiles.doctor()} if args.cmd == 'doctor' else handlers[args.cmd](args)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
