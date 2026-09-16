#!/usr/bin/env python3
"""Run bounded Xenia integration checks and retain exact results, without model calls."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--node', default=shutil.which('node'))
    parser.add_argument('--node-modules-root', type=Path, help='Existing package directory used by the portable slide adapter')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--browser', action='store_true', help='Require installed Playwright and its browser')
    args = parser.parse_args()
    module_root = args.node_modules_root or (Path(os.environ['XENIA_NODE_MODULES_ROOT']) if os.environ.get('XENIA_NODE_MODULES_ROOT') else None)
    if module_root is not None and not module_root.is_dir():
        parser.error('node-modules-root must be an existing directory')
    output = args.output.resolve()
    if output.exists():
        parser.error('output directory must be new to preserve earlier evidence')
    output.mkdir(parents=True)
    checks = [
        ('suite-contracts', [sys.executable, 'validate_suite.py']),
        ('python-tests', [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v']),
    ]
    node_files = ['runtime_scene_test.mjs', 'runtime_slides_test.mjs']
    if args.browser:
        node_files += ['runtime_workbench_test.mjs', 'runtime_scene_browser_test.mjs']
    checks += [(name.removesuffix('.mjs'), [args.node or 'node', 'tests/' + name]) for name in node_files]
    records = []
    environment = dict(os.environ, XENIA_PROOF_DIR=str(output / 'browser'))
    if module_root is not None:
        environment['XENIA_NODE_MODULES_ROOT'] = str(module_root.resolve())
    if args.node:
        environment['PATH'] = str(Path(args.node).resolve().parent) + os.pathsep + environment.get('PATH', '')
    for name, command in checks:
        started = time.monotonic()
        try:
            process = subprocess.Popen(command, cwd=ROOT, env=environment, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, start_new_session=True)
            try:
                stdout, stderr = process.communicate(timeout=300)
            except subprocess.TimeoutExpired:
                # This process group belongs only to this check. Do not leave
                # its browser or renderer children behind when the budget ends.
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    stdout, stderr = process.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    stdout, stderr = process.communicate()
                log, code, status = stdout + stderr, None, 'timeout'
            else:
                log, code = stdout + stderr, process.returncode
                status = 'passed' if code == 0 else 'failed'
        except OSError as exc:
            log, code, status = str(exc).encode(), None, 'unavailable'
        logfile = output / (name + '.log')
        logfile.write_bytes(log)
        records.append(dict(name=name, command=command, status=status, exit_code=code,
                            elapsed_seconds=round(time.monotonic()-started, 3),
                            log=logfile.name, sha256=hashlib.sha256(log).hexdigest()))
        print(f'{name}: {status}', flush=True)
        (output / 'receipt.json').write_text(json.dumps({
            'schema_version': 1, 'scope': 'engineering checks; not creative quality or model parity',
            'python': sys.executable, 'node_modules_root': str(module_root.resolve()) if module_root else None, 'checks': records,
            'status': 'passed' if len(records) == len(checks) and all(r['status'] == 'passed' for r in records) else 'incomplete',
        }, indent=2) + '\n')
    return 0 if all(r['status'] == 'passed' for r in records) else 1


if __name__ == '__main__':
    raise SystemExit(main())
