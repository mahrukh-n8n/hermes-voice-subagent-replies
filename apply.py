#!/usr/bin/env python3
"""Version- and byte-checked application of the bundled Hermes source patch."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

PACKAGE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def safe_path(root, relative):
    path = root / relative
    if relative.is_absolute() or '..' in relative.parts or any(p.is_symlink() for p in [path, *path.parents] if p != root and root in p.parents):
        raise ValueError(f'unsafe source path: {relative}')
    if path.exists() and not path.is_file():
        raise ValueError(f'expected a regular file: {relative}')
    return path


def git(root, *args, capture=False):
    env = {name: value for name, value in os.environ.items() if not name.startswith('GIT_')}
    # Extracted Docker source is sometimes nested under a different Git checkout.
    # Do not let git apply interpret paths relative to that repository.
    env['GIT_CEILING_DIRECTORIES'] = str(root.parent)
    return subprocess.run(['git', *args], cwd=root, env=env, text=True, check=True, capture_output=capture)


def verify_version(root, baseline):
    stamp = safe_path(root, Path('install-stamp.json'))
    if stamp.exists():
        installed = json.loads(stamp.read_text())
        if installed.get('commit') != baseline['commit'] or installed.get('displayVersion') != baseline['version']:
            raise ValueError('install-stamp version/commit mismatch')
    if (root / '.git').exists():
        if git(root, 'rev-parse', 'HEAD', capture=True).stdout.strip() != baseline['commit']:
            raise ValueError('Git HEAD does not match the exact supported Hermes commit')
    elif not stamp.exists():
        raise ValueError('need a Hermes Git checkout or the CI install-stamp.json')


def backup(root, directory, files, version, operation):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, filename = tempfile.mkstemp(prefix=f'hermes-voice-{version}-{operation}-', suffix='.tar.gz', dir=directory)
    with os.fdopen(fd, 'wb') as stream, tarfile.open(fileobj=stream, mode='w:gz') as archive:
        for relative, path in files.items():
            if path.exists():
                archive.add(path, arcname=relative.as_posix(), recursive=False)
    return filename


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('check', 'apply', 'revert'))
    parser.add_argument('source', type=Path, help='isolated Hermes source root (not dist-webapp)')
    parser.add_argument('--backup-dir', type=Path, help='backup location; default: a sibling directory')
    args = parser.parse_args()
    root = args.source.resolve(strict=True)
    baseline = json.loads((PACKAGE / 'baseline.json').read_text())
    patch = PACKAGE / 'voice-subagent-replies.patch'
    if digest(patch) != baseline['patch_sha256']:
        raise ValueError('patch does not match its manifest')
    verify_version(root, baseline)
    entries = {Path(name): hashes for name, hashes in baseline['files'].items()}
    files = {relative: safe_path(root, relative) for relative in entries}
    before = {relative: hashes['before'] for relative, hashes in entries.items()}
    after = {relative: hashes['after'] for relative, hashes in entries.items()}

    def snapshot():
        return {relative: digest(safe_path(root, relative)) for relative in entries}

    current = snapshot()
    if current == before:
        state, expected, reverse = 'pristine', after, []
    elif current == after:
        state, expected, reverse = 'patched', before, ['--reverse']
    else:
        changed = ', '.join(p.as_posix() for p in current if current[p] not in (before[p], after[p])) or 'mixed pre/post images'
        raise ValueError(f'source does not exactly match either supported state: {changed}')
    if (args.operation, state) in {('apply', 'patched'), ('revert', 'pristine')}:
        raise ValueError(f'cannot {args.operation}: source is already {state}')
    flags = ['apply', *reverse, '--whitespace=nowarn']
    git(root, *flags, '--check', str(patch))
    if args.operation == 'check':
        print(f'OK: Hermes {baseline["version"]} ({baseline["commit"]}), {state}')
        return

    directory = (args.backup_dir or root.parent / 'hermes-voice-backups').resolve()
    if directory == root or root in directory.parents:
        raise ValueError('backup directory must be outside the source root')
    filename = backup(root, directory, files, baseline['version'], args.operation)
    print(f'Backup: {filename}', flush=True)
    if snapshot() != current:
        raise ValueError('source changed during backup; no patch attempted')
    git(root, *flags, str(patch))
    if snapshot() != expected:
        raise ValueError(f'postcondition failed; recover original files from {filename}')
    print(f'{args.operation} verified on {len(files)} paths')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f'Refused: {error}')
