#!/usr/bin/env python3
"""Install peer-coworkers skill to Codex skills directory, overwriting any existing copy."""
import argparse, os, shutil, sys, tempfile, uuid
from pathlib import Path

REQUIRED = ('LICENSE', 'NOTICE', 'SKILL.md', 'references/model-selection.md',
            'scripts/cowork.py', 'scripts/profiles.py', 'scripts/audit.py')

def install(destination):
    root = Path(__file__).resolve().parents[1]
    dest = Path(os.path.abspath(destination.expanduser()))
    dest.parent.mkdir(parents=True, exist_ok=True)
    old, staging = None, Path(tempfile.mkdtemp(prefix='.peer-coworkers-install-', dir=dest.parent))
    try:
        shutil.copytree(root / 'skills' / 'peer-coworkers', staging, dirs_exist_ok=True, symlinks=False,
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        for name in ('LICENSE', 'NOTICE'):
            shutil.copyfile(root / name, staging / name)
        for rel in REQUIRED:
            if not (staging / rel).is_file():
                raise RuntimeError(f'missing package file: {rel}')
        if dest.exists() or dest.is_symlink():
            old = dest.parent / f'.peer-coworkers-old-{uuid.uuid4().hex[:8]}'
            dest.rename(old)
        try:
            staging.rename(dest)
        except OSError as publish_error:
            if old is not None:
                try:
                    if dest.exists() or dest.is_symlink():
                        raise RuntimeError(f'destination occupied: {dest}')
                    old.rename(dest)
                except (OSError, RuntimeError) as rollback_error:
                    raise RuntimeError(f'publish failed: {publish_error}; rollback failed: {rollback_error}; backup: {old}') from rollback_error
            raise
        if old is not None:
            if old.is_dir() and not old.is_symlink():
                shutil.rmtree(old)
            else:
                old.unlink()
        return dest
    finally:
        shutil.rmtree(staging, ignore_errors=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dest', type=Path, default=Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex') / 'skills' / 'peer-coworkers')
    try:
        print(f'Installed: {install(p.parse_args().dest)}')
        return 0
    except (OSError, RuntimeError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
