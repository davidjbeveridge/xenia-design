#!/usr/bin/env python3
"""One-shot final release edits, removed after successful application."""
from pathlib import Path
import hashlib
import subprocess
import textwrap
ROOT = Path(__file__).resolve().parents[1]
NEW = []

def patch(path, old, new):
    p = ROOT / path
    text = p.read_text(encoding='utf-8')
    if old not in text:
        raise RuntimeError('Expected source not found: ' + path + ': ' + old[:100])
    p.write_text(text.replace(old, new, 1), encoding='utf-8')

def put(path, text):
    p = ROOT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(textwrap.dedent(text).lstrip('\n').rstrip() + '\n', encoding='utf-8')
    NEW.append(path)

# This is an actual native exporter integration test, not a mock.
# Make its optional prerequisites explicit; never bypass production capability checks.
patch('tests/test_runtime_adapter_registry.py',
      '    @unittest.skipUnless(NODE.is_file(), "Node unavailable")\n    def test_slides_export_is_hash_bound_native_and_reusable(self):',
      '    @unittest.skipUnless(NODE.is_file() and importlib.util.find_spec("PIL") and (NODE_MODULES / "@oai" / "artifact-tool" / "package.json").is_file(), "Node/Pillow/@oai/artifact-tool unavailable: native slide integration not exercised")\n    def test_slides_export_is_hash_bound_native_and_reusable(self):')

# Do not discover an imported TestCase a second time.
patch('tests/test_workflow_boundaries.py',
      'from test_design_workflow import W, WorkflowTests, load, ROOT',
      'import test_design_workflow as workflow_fixtures\nW, load, ROOT = workflow_fixtures.W, workflow_fixtures.load, workflow_fixtures.ROOT')
patch('tests/test_workflow_boundaries.py',
      'return WorkflowTests().complete(temp, **kwargs)',
      'return workflow_fixtures.WorkflowTests().complete(temp, **kwargs)')

w = 'skills/xenia-discovery/scripts/discovery_tool.py'
patch(w, "        if final and stage == 'production':\n            if asset.get('required') and asset.get('status') != 'ready':",
      "        if final and stage == 'production' and not review_only:\n            if asset.get('status') == 'placeholder' or (asset.get('required') and asset.get('status') != 'ready'):")
patch(w, "errors.append('required production asset is unfinished: ' + asset['id'])",
      "errors.append('production asset is unfinished: ' + asset['id'])")

# Stage labels must appear in human-readable output, not only JSON.
g = 'skills/xenia-production-gate/scripts/gate_tool.py'
patch(g, 'def markdown_report(result: dict[str, Any]) -> str:\n    lines = [',
      '''def markdown_report(result: dict[str, Any]) -> str:
    delivery_stage = result.get("delivery_stage")
    stage_note = (f"**Delivery stage:** {delivery_stage}. This is not production readiness."
                  if delivery_stage in {"concept", "prototype"}
                  else f"**Delivery stage:** {delivery_stage or 'not declared (legacy record)'}")
    lines = [''')
patch(g, '        f"**Status:** {result[\'status\']}",',
      '        f"**Status:** {result[\'status\']}",\n        stage_note,')

r = 'skills/xenia-design-director/scripts/runbook.py'
patch(r, '    if scope not in SCOPES:', '    if not isinstance(scope, str) or scope not in SCOPES:')

put('tests/test_release_boundaries.py', '''
from pathlib import Path
import json
import shutil
import sys
import tempfile
import unittest
import test_design_workflow as fixtures
sys.path.insert(0, str(fixtures.ROOT / 'skills/xenia-design-director'))
from runtime.adapter_registry import register_adapter_actions
from runtime.engine import Runtime

W, ROOT = fixtures.W, fixtures.ROOT

class ReleaseBoundaryTests(unittest.TestCase):
    def test_optional_visible_placeholder_is_not_production_ready(self):
        with tempfile.TemporaryDirectory() as temp:
            w = fixtures.WorkflowTests().complete(temp)
            w['assets'] = [{'id': 'photo', 'medium': 'image', 'required': False, 'status': 'placeholder',
                            'purpose': 'example', 'meaning': 'context', 'rights': 'cleared',
                            'label': 'Image to be replaced', 'replacement_brief': 'Approved workplace image',
                            'evidence': ['proof']}]
            self.assertTrue(any('unfinished' in e for e in W.validate_workflow(w, True, temp)['errors']))
            w['assets'][0]['status'] = 'omitted'
            self.assertEqual(W.validate_workflow(w, True, temp)['errors'], [])

    def test_concept_and_prototype_reports_do_not_claim_production(self):
        gate = fixtures.load('release_gate', 'skills/xenia-production-gate/scripts/gate_tool.py')
        result = {'status': 'PASS', 'critic_score': 9.2, 'functional': {'passed': 1, 'total': 1},
                  'summary': {'active_failures': 0, 'active_warnings': 0, 'waived': 0}, 'issues': []}
        for stage in ('concept', 'prototype'):
            text = gate.markdown_report(dict(result, delivery_stage=stage))
            self.assertIn('**Delivery stage:** ' + stage, text)
            self.assertIn('not production readiness', text)

    @unittest.skipUnless(shutil.which('node'), 'Node unavailable')
    def test_missing_native_slide_package_blocks_without_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); (root / 'node_modules').mkdir()
            (root / 'deck.json').write_text(json.dumps({'identity': {'font': 'Arial'}, 'slides': [{'layout': 'title', 'title': 'Example'} for _ in range(6)]}))
            intent = {'schema_version': 1, 'audience': 'users', 'outcome': 'artifact', 'ambition': 'standard',
                      'identity_fidelity': 'strict', 'experience_freedom': 'constrained', 'media': ['slides'],
                      'constraints': ['bounded'], 'claims': [], 'preferences': {}, 'protected_strengths': [],
                      'representation_constraints': {}}
            stage = {'schema_version': 1, 'id': 'slides-export', 'deps': [], 'inputs': ['deck.json'],
                     'execution_class': 'deterministic', 'budget': {'max_active_seconds': 60, 'max_attempts': 1},
                     'outputs': ['slides/deck.pptx', 'slides/deck.pptx.inspect.ndjson', 'slides/receipt.json', *[f'slides/slide-{i}.png' for i in range(1, 7)]],
                     'checks': ['slides-ooxml', 'slides-receipt'], 'status': 'ready'}
            run = Runtime(root, 'missing-package')
            register_adapter_actions(run, {'node_path': shutil.which('node'), 'node_modules_root': str(root / 'node_modules')})
            run.init(intent, [stage])
            with self.assertRaisesRegex(ValueError, 'artifact-tool'):
                run.execute('slides-export', 'slides-export', {'spec': 'deck.json'})
            self.assertFalse((root / 'slides/deck.pptx').exists())
''')

notes = ROOT / 'docs/RELEASE-3.1.0.md'
notes.write_text(notes.read_text() + '''
## Test environment and limits

CI installs Pillow, python-docx, FFmpeg, and Playwright/Chromium and runs real browser, media, document, installer, and workflow tests. Native slide-export integration additionally needs a separately configured `@oai/artifact-tool` package. Those two optional integration tests explicitly skip when that package is absent; the missing-package rejection path is tested and remains blocking. A skip is not evidence that native slide rendering passed. Behavioral evaluation scenarios are supplied for host/human evaluation, not represented as completed creative benchmarks.
''')
Path(__file__).unlink()
tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
paths = sorted({name for name in [*tracked, *NEW] if name and name != 'SHA256SUMS' and not name.startswith('.github/') and (ROOT / name).is_file()})
(ROOT / 'SHA256SUMS').write_text(''.join(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() + '  ' + name + '\n' for name in paths))
print('Applied final release boundary checks and explicit optional-dependency coverage.')
