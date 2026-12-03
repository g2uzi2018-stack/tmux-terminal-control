"""Git worktree-tree baseline and out-of-scope diff reporting without touching .git."""
import hashlib, os, shutil, subprocess, tempfile
from pathlib import Path

def git(cwd, *args, env=None, text=True, check=True):
    cmd = ['git', '-C', str(cwd), '-c', 'core.hooksPath=/dev/null', '-c', 'core.fsmonitor=false', *args]
    p = subprocess.run(cmd, capture_output=True, env=env, timeout=30)
    if p.returncode and check:
        raise RuntimeError(p.stderr.decode('utf-8', 'backslashreplace').strip() or f'git {args[0]} failed')
    out = p.stdout.decode('utf-8', 'backslashreplace') if text else p.stdout
    return out if check else (out.strip() if not p.returncode else out[:0])

def normalize_write_path(cwd, raw):
    if not raw or not raw.strip() or '\x00' in raw:
        raise RuntimeError('write path must be nonblank')
    p = Path(raw)
    if p.is_absolute() or '..' in p.parts or '.git' in p.parts:
        raise RuntimeError(f'write path must be repo-relative without .. or .git: {raw}')
    if not (cwd / p).resolve().is_relative_to(cwd):
        raise RuntimeError(f'write path escapes workspace via symlink: {raw}')
    return p.as_posix().rstrip('/') or '.'

def git_env(run_dir, cwd):
    obj_dir = Path(run_dir) / 'objects'
    for sub in ('info', 'pack'):
        (obj_dir / sub).mkdir(parents=True, exist_ok=True)
    alt = os.path.abspath(os.path.join(str(cwd), git(cwd, 'rev-parse', '--git-path', 'objects').strip()))
    return {**os.environ, 'GIT_OBJECT_DIRECTORY': str(obj_dir), 'GIT_ALTERNATE_OBJECT_DIRECTORIES': alt}

def worktree_tree(run_dir, cwd):
    """Snapshot tracked + nonignored untracked files via temp index without writing .git."""
    real_idx = os.path.abspath(os.path.join(str(cwd), git(cwd, 'rev-parse', '--git-path', 'index').strip()))
    with tempfile.TemporaryDirectory() as tmp:
        idx = Path(tmp) / 'index'
        if os.path.exists(real_idx):
            shutil.copy2(real_idx, idx)
        env = {**git_env(run_dir, cwd), 'GIT_INDEX_FILE': str(idx)}
        git(cwd, 'add', '-A', env=env)
        return git(cwd, 'write-tree', env=env).strip()

def index_digest(cwd):
    return hashlib.sha256(git(cwd, 'ls-files', '-s', '-z', text=False)).hexdigest()

def snapshot(run_dir, cwd):
    return {'tree': worktree_tree(run_dir, cwd), 'head': git(cwd, 'rev-parse', '--verify', 'HEAD', check=False),
            'branch': git(cwd, 'symbolic-ref', '--quiet', 'HEAD', check=False), 'index': index_digest(cwd)}

def report(run_dir, run, start_snap, end_snap=None):
    cwd = Path(run['cwd'])
    end_snap = end_snap if end_snap is not None else snapshot(run_dir, cwd)
    base_tree, cur_tree = start_snap['tree'], end_snap['tree']
    env = git_env(run_dir, cwd)
    raw = git(cwd, 'diff-tree', '-r', '--name-only', '-z', base_tree, cur_tree, env=env, text=False)
    changed = raw.rstrip(b'\0').split(b'\0') if raw else []
    write_paths = [os.fsencode(path) for path in run.get('write_paths', [])]
    outside = [p for p in changed if not any(w == b'.' or p == w or p.startswith(w + b'/') for w in write_paths)]
    return {'changed': [p.decode('utf-8', 'backslashreplace') for p in changed],
            'outside_write_paths': [p.decode('utf-8', 'backslashreplace') for p in outside],
            'head_moved': start_snap['head'] != end_snap['head'],
            'branch_changed': start_snap['branch'] != end_snap['branch'],
            'index_changed': start_snap['index'] != end_snap['index'], 'base_tree': base_tree,
            'current_tree': cur_tree, 'stat': git(cwd, 'diff-tree', '--stat', base_tree, cur_tree, env=env).strip()}
