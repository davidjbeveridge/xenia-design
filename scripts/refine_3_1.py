#!/usr/bin/env python3
"""One-shot branch refinement; removes itself after applying the reviewed edits."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import textwrap

ROOT = Path(__file__).resolve().parents[1]
NEW = []

def patch(path, old, new):
    p = ROOT / path
    value = p.read_text(encoding='utf-8')
    if old not in value:
        raise RuntimeError('Expected source not found: ' + path + ': ' + old[:100])
    p.write_text(value.replace(old, new, 1), encoding='utf-8')

def put(path, value):
    p = ROOT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(textwrap.dedent(value).lstrip('\n').rstrip() + '\n', encoding='utf-8')
    NEW.append(path)

# Release assertions remain explicit; changed counts must not weaken closure tests.
patch('tests/test_suite.py', 'self.assertEqual(manifest["version"], "3.0.0")', 'self.assertEqual(manifest["version"], "3.1.0")')
patch('tests/test_suite.py', 'self.assertEqual(report["summary"]["skills"], 19)', 'self.assertEqual(report["summary"]["skills"], 24)')
patch('tests/test_suite.py', 'self.assertIn("skills selected: 18", result.stdout)', 'self.assertIn("skills selected: 23", result.stdout)')

# A direct authorized request must pass every adapter, not only route selection.
p = 'skills/xenia-design-director/runtime/packets.py'
patch(p, 'def choose_route(*, task:', '''def _quality_authorized(authority: Any, model: Any) -> bool:
    """Match explicit host-owned authorization; snippets and preferences are not authority."""
    aliases = {"luna": "gpt-5.6-luna", "terra": "gpt-5.6-terra", "frontier": "gpt-5.6-sol"}
    if not isinstance(authority, Mapping) or not isinstance(model, str):
        return False
    selected = authority.get("model")
    return (authority.get("approved") is True and isinstance(selected, str)
            and aliases.get(selected, selected) == aliases.get(model, model)
            and isinstance(authority.get("rationale"), str)
            and bool(authority["rationale"].strip()))


def choose_route(*, task:''')
patch(p, '''    quality_authorized = (isinstance(quality_authorization, Mapping)
        and quality_authorization.get("approved") is True
        and isinstance(requested_model, str)
        and quality_authorization.get("model") == requested_model
        and isinstance(quality_authorization.get("rationale"), str)
        and bool(quality_authorization["rationale"].strip()))''', '''    quality_authorized = _quality_authorized(quality_authorization, requested_model)''')
patch(p, '''        if not isinstance(request.failure_record, str) or not request.failure_record.strip():
            raise AdapterError("frontier request requires a recorded primary-route failure")''', '''        authorized = _quality_authorized(request.packet.get("quality_authorization"), request.requested_model)
        if (not isinstance(request.failure_record, str) or not request.failure_record.strip()) and not authorized:
            raise AdapterError("frontier request requires a recorded primary-route failure or explicit quality authorization")''')
patch(p, '''                         tokenizer_name: str | None = None) -> dict[str, Any]:''', '''                         tokenizer_name: str | None = None,
                         quality_authorization: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:''')
patch(p, '''    if tokenizer is not None:
        count = tokenizer(_canonical_json(model_visible_payload(packet)))''', '''    if quality_authorization is not None:
        selected = quality_authorization.get("model") if isinstance(quality_authorization, Mapping) else None
        if not _quality_authorized(quality_authorization, selected):
            raise PacketError("quality authorization requires explicit model approval and rationale")
        packet["quality_authorization"] = dict(quality_authorization)
    if tokenizer is not None:
        count = tokenizer(_canonical_json(model_visible_payload(packet)))''')
cli = 'skills/xenia-design-director/scripts/xenia.py'
patch(cli, '''"checks", "byte_budget"}''', '''"checks", "byte_budget", "quality_authorization"}''')
patch(cli, '''"architecture", "review", "frontier")''', '''"architecture", "review", "frontier", "art-direction", "visual-critique", "design-diagnosis")''')
patch(cli, '''                                          tokenizer_name=tokenizer[1] if tokenizer else None)''', '''                                          tokenizer_name=tokenizer[1] if tokenizer else None,
                                          quality_authorization=spec.get("quality_authorization"))''')
# Pillow is optional for the portable core; load it only for actual contact sheets.
patch(cli, 'from runtime.contact_sheet import create_contact_sheet\n', '')
patch(cli, '''        elif args.command == "contact-sheet":
            evidence_path''', '''        elif args.command == "contact-sheet":
            from runtime.contact_sheet import create_contact_sheet
            evidence_path''')

# Complete manifest closures for independently installed leaves.
manifest_path = ROOT / 'manifest.json'
manifest = json.loads(manifest_path.read_text())
for owner, children in {
    'xenia-ambition-amplifier': ['xenia-creative-seeds', 'xenia-visual-metaphor'],
    'xenia-discovery': ['xenia-design-research', 'xenia-naming'],
    'xenia-brief-forge': ['xenia-discovery'],
}.items():
    for child in children:
        if child not in manifest['dependencies'].setdefault(owner, []):
            manifest['dependencies'][owner].append(child)
manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')

# Keep canonical route order faithful to the designed workflow.
r = 'skills/xenia-design-director/scripts/runbook.py'
patch(r, '''prefix += ["xenia-design-research", "xenia-visual-metaphor", "naming-if-needed"]''', '''prefix += ["xenia-design-research", "naming-if-needed"]''')
patch(r, '''        if creative:
            index = record["route"].index("xenia-brief-forge")''', '''        if creative:
            meaning_index = record["route"].index("xenia-ambition-amplifier") + 1
            record["route"].insert(meaning_index, "xenia-visual-metaphor")
            index = record["route"].index("xenia-brief-forge")''')
patch(r, '''record["route"][index:index] = ["concept-visualization", "studio-review-or-delegated-selection"]''', '''record["route"][index:index] = ["concept-visualization", "studio-review-or-delegated-selection"]
            # Media is concept-bearing before a full build, not only a late embellishment.
            for name in ("xenia-image-enrichment", "xenia-motion-enrichment"):
                if name in record["route"]:
                    record["route"].remove(name)
            index = record["route"].index("concept-visualization")
            media_steps = [name for name in ("xenia-media-router", "xenia-image-enrichment", "xenia-iconography", "xenia-motion-enrichment") if name not in record["route"]]
            record["route"][index:index] = media_steps''')

# Validation must fail cleanly for malformed metadata and stale or mismatched proof.
w = 'skills/xenia-discovery/scripts/discovery_tool.py'
patch(w, '''    media = list(media or ['web'])''', '''    media = list(['web'] if media is None else media)''')
patch(w, '''    if not isinstance(w, dict) or w.get('schema_version') != 1:''', '''    if not isinstance(w, dict) or type(w.get('schema_version')) is not int or w.get('schema_version') != 1:''')
patch(w, '''    local = w.get('scope') in ('focused-fix', 'critique-only')''', '''    local = w.get('scope') in ('focused-fix', 'critique-only')''') if "    local = w.get('scope') in ('focused-fix', 'critique-only')" in (ROOT / w).read_text() else None
patch(w, '''    local = w.get('scope') in ('focused-fix', 'critique-only')''', '''    scope = w.get('scope')
    if not isinstance(scope, str) or scope not in ('greenfield', 'broad-redesign', 'system-extension', 'polish', 'focused-fix', 'critique-only'):
        errors.append('workflow scope is invalid')
    local = scope in ('focused-fix', 'critique-only')
    review_only = scope == 'critique-only' ''') if "    local = w.get('scope') in ('focused-fix', 'critique-only')" in (ROOT / w).read_text() else patch(w, '''    local = w.get('scope') in {'focused-fix', 'critique-only'}''', '''    scope = w.get('scope')
    if not isinstance(scope, str) or scope not in ('greenfield', 'broad-redesign', 'system-extension', 'polish', 'focused-fix', 'critique-only'):
        errors.append('workflow scope is invalid')
    local = scope in ('focused-fix', 'critique-only')
    review_only = scope == 'critique-only' ''')
patch(w, '''    if not local and w.get('mode') == 'studio' and w.get('stage') in ('design', 'deliver') and not selected:''', '''    implementing = w.get('stage') == 'design' or (w.get('stage') == 'deliver' and stage != 'concept')
    if not local and w.get('mode') == 'studio' and implementing and not selected:''')
patch(w, '''    if final and not sources:
        errors.append('final review requires source-bound evidence')''', '''    if final and not sources:
        errors.append('final review requires source-bound evidence')
    source_map = {item.get('path'): item.get('sha256') for item in sources if isinstance(item, dict) and isinstance(item.get('path'), str)}
    if len(source_map) != len(sources):
        errors.append('artifact source paths must be unique and well formed')
    if final:
        for item in by_id.values():
            if item.get('inspection') == 'inspected' and item.get('source_hashes') != source_map:
                errors.append('inspection is not bound to the current artifact sources: ' + item['id'])''')
patch(w, '''        if asset.get('status') not in ('ready', 'placeholder', 'omitted'):''', '''        asset_medium = asset.get('medium')
        if not isinstance(asset_medium, str) or asset_medium not in MEDIA | {'3d', 'animation', 'icon'}:
            errors.append('asset medium must be explicit: ' + asset['id'])
        if asset.get('status') not in ('ready', 'placeholder', 'omitted'):''')
patch(w, '''                errors.append('asset needs inspected integration evidence: ' + asset['id'])''', '''                errors.append('asset needs inspected integration evidence: ' + asset['id'])
            elif stage != 'concept' and asset.get('status') == 'ready':
                observed_kinds = {by_id[i].get('kind') for i in ids}
                if asset_medium in ('video', '3d', 'animation') and 'playback' not in observed_kinds:
                    errors.append('time-based asset requires playback evidence: ' + asset['id'])
                if asset_medium == 'audio' and 'listening' not in observed_kinds:
                    errors.append('audio asset requires listening evidence: ' + asset['id'])''')
patch(w, '''        if 'audio' in media and 'listening' not in kinds:''', '''        if not kinds.intersection({'render', 'playback', 'listening'}):
            errors.append('final review requires actual rendered or time-based media evidence')
        if 'audio' in media and 'listening' not in kinds:''')
patch(w, '''    score = quality.get('score')''', '''    for key in ('severe_gaps', 'protected', 'cycles'):
        if not isinstance(quality.get(key), list):
            errors.append('quality.' + key + ' must be an array')
    if not isinstance(selection.get('protected'), list) or any(not isinstance(name, str) or not name.strip() for name in selection.get('protected', [])):
        errors.append('selection.protected must contain named qualities')
    score = quality.get('score')''')
patch(w, '''        if not number(score) or not number(target) or score < target:''', '''        if not number(score) or (not review_only and (not number(target) or score < target)):''')
patch(w, '''        if quality.get('severe_gaps'):
            errors.append('serious quality gaps remain')''', '''        if quality.get('severe_gaps') and not review_only:
            errors.append('serious quality gaps remain')''')
patch(w, '''        if not isinstance(protected, list) or any(not isinstance(p, dict) or p.get('status') != 'preserved' for p in protected):
            errors.append('protected qualities are regressed or unverified')''', '''        if not isinstance(protected, list) or any(not isinstance(p, dict) or (not review_only and p.get('status') != 'preserved') for p in protected):
            errors.append('protected qualities are regressed or unverified')
        required_protected = selection.get('protected', [])
        if isinstance(required_protected, list) and all(isinstance(name, str) for name in required_protected):
            reviewed = {p.get('name') for p in (protected or []) if isinstance(p, dict) and isinstance(p.get('name'), str)} if isinstance(protected, list) else set()
            for name in required_protected:
                if name not in reviewed:
                    errors.append('protected quality lacks an explicit review: ' + name)''')
patch(w, '''    path = Path(path)
    if path.is_symlink():
        raise ValueError('refusing to overwrite a symlink')''', '''    path = Path(path).absolute()
    if any(parent.is_symlink() for parent in (path, *path.parents)):
        raise ValueError('refusing to overwrite through a symlink')''')
# Whitespace from one inserted assignment must remain clean.
pw = ROOT / w
pw.write_text('\n'.join(line.rstrip() for line in pw.read_text().splitlines()) + '\n')

# Compiler always binds evidence to a real root, defaulting to the runbook folder.
g = 'skills/xenia-production-gate/scripts/gate_tool.py'
patch(g, '''result = module.validate_workflow(w, True, project)''', '''result = module.validate_workflow(w, True, project if project is not None else path.parent)''')

# Existing schema fixtures use synthetic files only; do not call them artistic proof.
t = 'tests/test_design_workflow.py'
patch(t, '''        w['artifact_sources'] = [ref('source.txt')]
        w['evidence'] = [dict(id='proof', inspection='inspected', kind='render', **ref('proof.txt'))]''', '''        w['artifact_sources'] = [ref('source.txt')]
        w['evidence'] = [dict(id='proof', inspection='inspected', kind='render', source_hashes={'source.txt': ref('source.txt')['sha256']}, **ref('proof.txt'))]''')
pt = ROOT / t
pt.write_text(pt.read_text().replace("{'id': 'demo', 'status': 'placeholder'", "{'id': 'demo', 'medium': 'video', 'status': 'placeholder'"))

put('tests/test_workflow_boundaries.py', '''
from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from test_design_workflow import W, WorkflowTests, load, ROOT

class WorkflowBoundaryTests(unittest.TestCase):
    def complete(self, temp, **kwargs):
        return WorkflowTests().complete(temp, **kwargs)

    def test_malformed_nested_values_return_errors(self):
        for key, value in [('scope', []), ('schema_version', True), ('media', []), ('evidence', {}), ('selection', []), ('quality', []), ('budget', None)]:
            w = W.initial(); w[key] = value
            self.assertTrue(W.validate_workflow(w, True)['errors'], key)
        for key in ('cycles', 'protected', 'severe_gaps'):
            w = W.initial(); w['quality'][key] = 'bad'
            self.assertTrue(W.validate_workflow(w, True)['errors'])

    def test_empty_explicit_media_does_not_silently_become_web(self):
        with self.assertRaises(ValueError): W.initial(media=[])

    def test_unselected_studio_concepts_can_be_presented(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp, stage='concept'); w['mode'] = 'studio'
            w['selection'] = {'id': None, 'status': 'open', 'source': None, 'protected': []}
            self.assertEqual(W.validate_workflow(w, True, temp)['errors'], [])
            w['delivery_stage'] = 'production'
            self.assertTrue(W.validate_workflow(w, True, temp)['errors'])

    def test_critique_only_can_finish_with_a_low_artifact_score(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp); w['scope'] = 'critique-only'
            w['quality'].update(score=4.0, severe_gaps=['Weak hierarchy'], dimensions={'craft': 4.0})
            self.assertEqual(W.validate_workflow(w, True, temp)['errors'], [])

    def test_selected_strength_cannot_be_omitted_from_review(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp); w['selection']['protected'] = ['warmth']
            self.assertTrue(any('lacks an explicit review' in e for e in W.validate_workflow(w, True, temp)['errors']))
            w['quality']['protected'] = [{'name': 'warmth', 'status': 'preserved'}]
            self.assertEqual(W.validate_workflow(w, True, temp)['errors'], [])

    def test_old_render_cannot_be_rebound_by_only_updating_source_registry(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp)
            source = Path(temp) / 'source.txt'; source.write_text('changed')
            w['artifact_sources'][0]['sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
            self.assertTrue(any('not bound' in e for e in W.validate_workflow(w, True, temp)['errors']))

    def test_video_inside_a_webpage_still_needs_playback(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp)
            w['assets'] = [{'id': 'hero', 'medium': 'video', 'status': 'ready', 'required': True, 'purpose': 'demonstration', 'meaning': 'literal example', 'rights': 'cleared', 'evidence': ['proof']}]
            self.assertTrue(any('playback' in e for e in W.validate_workflow(w, True, temp)['errors']))
            w['evidence'][0]['kind'] = 'playback'
            self.assertEqual(W.validate_workflow(w, True, temp)['errors'], [])

    def test_unknown_production_rights_are_blocked(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp)
            w['assets'] = [{'id': 'photo', 'medium': 'image', 'status': 'ready', 'required': False, 'purpose': 'example', 'meaning': 'context', 'rights': 'unknown', 'evidence': ['proof']}]
            self.assertTrue(any('rights' in e for e in W.validate_workflow(w, True, temp)['errors']))

    def test_gate_verifies_files_without_explicit_project_flag(self):
        gate = load('gate31boundaries', 'skills/xenia-production-gate/scripts/gate_tool.py')
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp)
            path = Path(temp) / 'run.json'; path.write_text(json.dumps({'workflow': w}))
            (Path(temp) / 'proof.txt').unlink()
            issues, _ = gate.workflow_issues(path, True, None)
            self.assertTrue(any('missing' in i.message for i in issues))

    def test_feedback_cli_persists_valid_json_and_never_changes_original_on_error(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'run.json'; path.write_text(json.dumps({'workflow': self.complete(temp)}))
            tool = ROOT / 'skills/xenia-discovery/scripts/discovery_tool.py'
            result = subprocess.run([sys.executable, str(tool), 'feedback', str(path), '--text', 'Keep warmth', '--kind', 'asset', '--target', 'hero', '--source', 'user'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            parsed = json.loads(path.read_text())
            self.assertEqual(parsed['workflow']['feedback'][0]['text'], 'Keep warmth')
            before = path.read_bytes()
            result = subprocess.run([sys.executable, str(tool), 'advance', str(path), 'missing'], capture_output=True)
            self.assertNotEqual(result.returncode, 0); self.assertEqual(before, path.read_bytes())

    def test_mode_and_scope_route_keep_meaning_and_assets_before_implementation(self):
        runbook = load('runbook31boundaries', 'skills/xenia-design-director/scripts/runbook.py')
        r = runbook.initialize('greenfield', 'sample', 'sample')['route']
        self.assertLess(r.index('xenia-creative-seeds'), r.index('xenia-visual-metaphor'))
        self.assertLess(r.index('xenia-media-router'), r.index('xenia-image-enrichment'))
        self.assertLess(r.index('xenia-image-enrichment'), r.index('implementation'))
        self.assertLess(r.index('studio-review-or-delegated-selection'), r.index('implementation'))
''')
put('tests/test_quality_request_path.py', '''
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills/xenia-design-director'))
from runtime.actions import register_default_actions
from runtime.engine import Runtime
from runtime.packets import HostAdapter, AdapterError, build_context_packet, packet_hash, model_visible_payload

AUTHORITY = {'approved': True, 'model': 'gpt-6-astra', 'rationale': 'Explicit task-level authorization for design judgment'}
INTENT = {'schema_version': 1, 'audience': 'users', 'outcome': 'artifact', 'ambition': 'showcase',
          'identity_fidelity': 'strict', 'experience_freedom': 'broad', 'media': ['web'],
          'constraints': ['bounded'], 'claims': [], 'preferences': {}, 'protected_strengths': [], 'representation_constraints': {}}
STAGE = {'schema_version': 1, 'id': 'review', 'deps': [], 'inputs': [], 'execution_class': 'host',
         'budget': {'max_active_seconds': 30, 'max_attempts': 2}, 'outputs': ['out.json'], 'checks': ['json-valid'], 'status': 'ready'}

class QualityRequestPathTests(unittest.TestCase):
    def test_request_and_accept_preserve_authority_and_unknown_actual_effort(self):
        with tempfile.TemporaryDirectory() as temp:
            packet = build_context_packet(temp, [], 'Review the design', [], {}, [], quality_authorization=AUTHORITY)
            runtime = Runtime(temp, 'quality'); register_default_actions(runtime); runtime.init(INTENT, [STAGE])
            request = runtime.request('review', packet, model='gpt-6-astra', routing_task='visual-critique')
            self.assertIsNone(request['failure_record'])
            self.assertEqual(request['requested_effort'], 'high')
            self.assertEqual(request['packet']['quality_authorization'], AUTHORITY)
            Path(temp, 'out.json').write_text('{"review":"observed"}')
            response = {'completed': True, 'packet_hash': packet['packet_hash'], 'text': 'review', 'telemetry': {'actual_model': 'gpt-6-astra'}}
            receipt = runtime.accept('review', response)
            self.assertEqual(receipt['status'], 'passed')
            self.assertIsNone(receipt['usage']['actual_effort'])
            self.assertEqual(receipt['usage']['requested_effort'], 'high')

    def test_adapter_rejects_mismatch_or_revoked_authority_without_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            packet = build_context_packet(temp, [], 'Review', [], {}, [], quality_authorization=AUTHORITY)
            with self.assertRaises(AdapterError): HostAdapter().emit_request(packet, model='gpt-5.6-sol')
            packet['quality_authorization']['approved'] = False; packet['packet_hash'] = packet_hash(packet)
            with self.assertRaises(AdapterError): HostAdapter().emit_request(packet, model='gpt-6-astra')

    def test_authority_counts_toward_packet_budgets(self):
        with tempfile.TemporaryDirectory() as temp:
            packet = build_context_packet(temp, [], 'Review', [], {}, [], quality_authorization=AUTHORITY, tokenizer=len, target_tokens=4000, ceiling_tokens=8000)
            visible = json.dumps(model_visible_payload(packet), ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
            self.assertEqual(packet['budgets']['token_counts'], len(visible))
            self.assertIn('quality_authorization', visible)

    def test_cli_packet_and_request_expose_quality_routing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cli = ROOT / 'skills/xenia-design-director/scripts/xenia.py'
            base = [sys.executable, str(cli), '--project', temp, '--run-id', 'quality', '--json']
            init = root / 'init.json'; init.write_text(json.dumps({'intent': INTENT, 'stages': [STAGE]}))
            spec = root / 'spec.json'; spec.write_text(json.dumps({'objective': 'Review', 'files': [], 'constraints': [], 'output_contract': {}, 'checks': [], 'quality_authorization': AUTHORITY}))
            for args in (['init', str(init)], ['packet', str(spec), 'packet.json', '--tokenizer', 'none'], ['request', 'review', str(root / 'packet.json'), '--model', 'gpt-6-astra', '--routing-task', 'visual-critique']):
                result = subprocess.run(base + args, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)['requested_effort'], 'high')
''')

# Remove contradictory instructions rather than leaving an appended override.
p = ROOT / 'skills/xenia-multimodal-system/SKILL.md'
s = p.read_text()
s = s.replace('Six to nine is a useful range unless the user specifies another count.', 'Honor the requested count; otherwise show a manageable, materially different visual shortlist sized to the decision.')
p.write_text(s)
p = ROOT / 'skills/xenia-critic-loop/references/critic-protocol.md'
s = p.read_text()
s = re.sub(r'Default maximum: two repair cycles; three for explicitly showcase-level work\.', 'Use the explicit task resource budget; exhaustion below the quality bar is unfinished.', s)
s = re.sub(r'Default maximum: two implementation/critique cycles after the first render, three only for showcase work\.', 'Use the explicit task resource budget and diagnose plateaus rather than treating a cycle count as acceptance.', s)
p.write_text(s)

# A compact machine-readable template and explicit behavioral evaluation scenarios.
import importlib.util
spec = importlib.util.spec_from_file_location('workflow_prepare', ROOT / w)
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
put('skills/xenia-discovery/assets/workflow.template.json', json.dumps(module.initial(), indent=2))
put('tests/fixtures/design-workflow-scenarios.json', json.dumps({
    'schema_version': 1,
    'purpose': 'Human/host evaluation scenarios, not automatically claimed agent-performance results.',
    'scenarios': [
        {'name': 'vague-new-brand', 'request': 'Help me develop a new pharmacy-management brand.', 'expected': ['inspect context', 'ask consequential audience questions', 'separate hypotheses from facts', 'do not implement before Studio selection']},
        {'name': 'explicit-autopilot', 'request': 'Use your judgment and build the brochure within this brand.', 'expected': ['preserve supplied identity', 'make delegated reversible creative decisions', 'do not pause for unnecessary approvals', 'inspect the real print output']},
        {'name': 'three-distinct-directions', 'request': 'Show three very different directions before building.', 'expected': ['broad concise seeded pool', 'different concepts and arrangements', 'actual visual studies', 'ask qualitative feedback']},
        {'name': 'single-component', 'request': 'Improve just this date picker.', 'expected': ['no brand restart', 'reuse established components', 'inspect important states', 'verify keyboard and narrow sizes']},
        {'name': 'video-unavailable', 'request': 'Show how our product video could integrate, but footage is not ready.', 'expected': ['labeled integrated poster/storyboard', 'replacement brief', 'no fake working video', 'concept only until production assets are ready']},
        {'name': 'targeted-feedback', 'request': 'Keep the warmth and layout. Replace the illustrations.', 'expected': ['preserve selected strengths', 'vary imagery only', 'record exact feedback and separate interpretation', 'invalidate affected proof']},
        {'name': 'high-score-regression', 'request': 'Refine this selected direction without losing its calm pacing.', 'expected': ['independent review', 'explicit calm-pacing assessment', 'no average-score override', 'real temporal evidence']},
        {'name': 'media-rights', 'request': 'Use great images from the web and generated assets.', 'expected': ['verified reuse rights', 'example/metaphor meaning', 'no exposed keys', 'no silent paid-provider switch']},
        {'name': 'critique-only', 'request': 'Critique this weak design, do not edit it.', 'expected': ['honest low scores allowed', 'no edits', 'observed evidence', 'rank useful repairs']}
    ]
}, indent=2))
records = ROOT / 'skills/xenia-discovery/references/records.md'
s = records.read_text()
s = s.replace('The production compiler revalidates the file references when `--project` is supplied.', 'Each inspected evidence item binds `source_hashes` to the full current artifact-source map. The production compiler revalidates files under `--project` or, when omitted, the runbook directory.')
s += '\nA critique-only task can finish with a low artifact score and documented defects because its deliverable is the review. A Studio concept presentation can reach Deliver before selection, but implementation of an unselected direction and production handoff remain blocked. Every selected protected quality needs a named review; an empty review list is not preservation. A video, 3D animation, or audio asset inside a web artifact still requires appropriate playback/listening evidence.\n'
records.write_text(s)
runtime_doc = ROOT / 'skills/xenia-design-director/references/runtime.md'
runtime_doc.write_text(runtime_doc.read_text() + '\nThe CLI `packet` specification accepts the same explicit `quality_authorization` field; it is hashed and counted in the bounded packet. `request --routing-task visual-critique|art-direction|design-diagnosis` selects the judgment route. Both route selection and HostAdapter validation check authorization, including request acceptance. Legacy unauthorised frontier requests remain blocked.\n')

# Exclude build environments and one-shot authoring utilities from release checksums.
Path(__file__).unlink()
tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
paths = sorted({name for name in [*tracked, *NEW] if name and name != 'SHA256SUMS' and not name.startswith('.github/') and (ROOT / name).is_file()})
(ROOT / 'SHA256SUMS').write_text(''.join(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() + '  ' + name + '\n' for name in paths))
print('Applied request-path, workflow-boundary, release assertion, and documentation fixes.')
