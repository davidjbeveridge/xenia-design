#!/usr/bin/env python3
"""Refresh the public package checksum inventory; never include dependencies or private runs."""
from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {'__pycache__', 'node_modules', '.git', '.visual-design'}


def inventory() -> list[Path]:
    # Preserve the established inventory, including already-reviewed public audit files.
    listed = set()
    for line in (ROOT / 'SHA256SUMS').read_text().splitlines():
        if line:
            _, name = line.split('  ', 1)
            listed.add(name)
    for directory in ('skills', 'tests', 'scripts'):
        for current, dirs, files in os.walk(ROOT / directory, followlinks=False):
            dirs[:] = [d for d in dirs if d not in EXCLUDED and not (Path(current)/d).is_symlink()]
            for name in files:
                path = Path(current) / name
                if name == '.DS_Store' or path.suffix in {'.pyc', '.pyo'}:
                    continue
                listed.add(path.relative_to(ROOT).as_posix())
    listed.update('docs/xenia-efficiency/' + name for name in (
        'IMPLEMENTATION.md', 'CONTINUATION.md', 'QUALITY-ANCHORS.md', 'BASELINE.md',
        'ENGINEERING-EVIDENCE.md', 'evaluation.json',
        'evidence/ollama-content-normalization-smoke.json', 'evidence/ollama-20b-content-smoke.json'))
    paths = []
    for name in sorted(listed):
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT) or not path.is_file():
            raise ValueError(f'checksum inventory is not a regular package file: {name}')
        paths.append(path)
    return paths


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    result = ''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}\n' for p in inventory())
    target = ROOT / 'SHA256SUMS'
    if args.check:
        matches = target.read_text() == result
        print('Checksum inventory current' if matches else 'Checksum inventory needs refresh')
        return 0 if matches else 1
    temporary = ROOT / '.SHA256SUMS.pending'
    with temporary.open('x') as stream:
        stream.write(result)
    os.replace(temporary, target)
    print(f'Updated {len(result.splitlines())} public package checksums')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
