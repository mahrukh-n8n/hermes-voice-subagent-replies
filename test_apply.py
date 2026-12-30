#!/usr/bin/env python3
"""Rehearse the patch in a fresh clone of the exact Hermes Git source."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
BASE = json.loads((HERE / 'baseline.json').read_text())


def run(*args, code=0):
    result = subprocess.run(args, text=True, capture_output=True)
    if result.returncode != code:
        raise RuntimeError(f'{args}: expected {code}, got {result.returncode}\n{result.stdout}{result.stderr}')
    return result.stdout + result.stderr


def hashes_match(root, side):
    for path, entry in BASE['files'].items():
        current = root / path
        digest = hashlib.sha256(current.read_bytes()).hexdigest() if current.exists() else None
        assert digest == entry[side], path


def verify_backup(directory, operation, side):
    matches = list(directory.glob(f'*-{operation}-*.tar.gz'))
    assert len(matches) == 1
    with tarfile.open(matches[0]) as archive:
        expected = {name: entry[side] for name, entry in BASE['files'].items() if entry[side] is not None}
        assert set(archive.getnames()) == set(expected)
        for name, digest in expected.items():
            assert hashlib.sha256(archive.extractfile(name).read()).hexdigest() == digest, name


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(f'Usage: {sys.argv[0]} /path/to/exact/hermes/git-checkout [expected-patched-ref]')
    origin = Path(sys.argv[1]).resolve(strict=True)
    expected_tree = (
        run('git', '-C', str(origin), 'rev-parse', f'{sys.argv[2]}^{{tree}}').strip()
        if len(sys.argv) == 3 else None
    )
    with tempfile.TemporaryDirectory(prefix='hermes-voice-rehearsal-') as scratch:
        directory = Path(scratch)
        root = directory / 'source'
        backups = directory / 'backups'
        run('git', 'clone', '--quiet', '--local', '--shared', '--no-checkout', str(origin), str(root))
        run('git', '-C', str(root), 'checkout', '--quiet', '--detach', BASE['commit'])

        def invoke(operation, target=root, code=0):
            return run(sys.executable, str(HERE / 'apply.py'), operation, str(target), '--backup-dir', str(backups), code=code)

        hashes_match(root, 'before')
        assert ', pristine' in invoke('check')
        assert not backups.exists()
        print(invoke('apply').splitlines()[-1])
        hashes_match(root, 'after')
        if expected_tree:
            run('git', '-C', str(root), 'add', '-A')
            assert run('git', '-C', str(root), 'write-tree').strip() == expected_tree
            run('git', '-C', str(root), 'reset', '--quiet', 'HEAD', '--')
            print(f'Full patched tree matches {expected_tree}')
        verify_backup(backups, 'apply', 'before')
        assert ', patched' in invoke('check')
        assert 'already patched' in invoke('apply', code=1)
        print(invoke('revert').splitlines()[-1])
        verify_backup(backups, 'revert', 'after')
        hashes_match(root, 'before')
        assert not run('git', '-C', str(root), 'status', '--short')
        assert ', pristine' in invoke('check')

        stamp = root / 'install-stamp.json'
        stamp.write_text(json.dumps({'displayVersion': '0.0.0', 'commit': BASE['commit']}))
        assert 'version/commit mismatch' in invoke('apply', code=1)
        stamp.unlink()
        tracked = next(name for name, entry in BASE['files'].items() if entry['before'])
        with (root / tracked).open('ab') as changed:
            changed.write(b'\n// unrelated local change\n')
        assert 'does not exactly match' in invoke('apply', code=1)
        assert len(list(backups.iterdir())) == 2
        print('Check/apply/check/revert/check, exact hashes, backup contents, version and local-edit refusal: PASS')


if __name__ == '__main__':
    main()
