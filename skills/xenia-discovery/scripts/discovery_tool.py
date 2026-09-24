#!/usr/bin/env python3
"""Validate additive workflow records and safely record scoped feedback."""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import tempfile

MEDIA = {'web', 'component', 'native', 'print', 'document', 'slides', 'diagram', 'image', 'video', 'audio', 'brand'}
STAGES = ('discover', 'design', 'deliver', 'feedback')
BASE_CHECKS = {'brief', 'rendered', 'visual', 'copy', 'subtraction', 'ai-tells', 'outcomes', 'delight', 'continuity', 'accessibility', 'rights', 'medium'}
RETURN_STAGE = {'brief': 'discover', 'brand': 'discover', 'direction': 'discover', 'asset': 'design', 'implementation': 'design', 'copy': 'deliver', 'polish': 'deliver'}

def initial(mode='autopilot', media=None, delivery_stage='production', scope='greenfield'):
    media = list(['web'] if media is None else media)
    if mode not in ('studio', 'autopilot') or delivery_stage not in ('concept', 'prototype', 'production'):
        raise ValueError('invalid mode or delivery stage')
    if not media or any(not isinstance(m, str) or m not in MEDIA for m in media) or len(set(media)) != len(media):
        raise ValueError('invalid or duplicate media')
    return {'schema_version': 1, 'mode': mode, 'media': media, 'delivery_stage': delivery_stage,
            'stage': 'discover', 'scope': scope, 'knowledge': [], 'research': [], 'metaphors': [], 'decisions': [],
            'candidates': [], 'selection': {'id': None, 'status': 'open', 'source': None, 'protected': []},
            'assets': [], 'evidence': [], 'artifact_sources': [], 'checks': {}, 'feedback': [],
            'quality': {'score': None, 'dimensions': {}, 'severe_gaps': [], 'protected': [], 'cycles': [],
                        'requested_model': None, 'actual_model': None, 'requested_effort': None, 'actual_effort': None,
                        'isolation': 'unknown'},
            'budget': {'max_cycles': 6, 'target_score': 9.0}, 'invalidated': []}

def number(value):
    return type(value) in (int, float) and math.isfinite(value)

def verify_file(root, item):
    name, expected = item.get('path'), item.get('sha256')
    if not isinstance(name, str) or not name or Path(name).is_absolute() or '..' in Path(name).parts:
        return 'file path must be project-relative without traversal'
    if not isinstance(expected, str) or len(expected) != 64 or any(c not in '0123456789abcdef' for c in expected):
        return 'file needs a SHA-256'
    if root is not None:
        root = Path(root).resolve()
        raw = root / name
        probe = raw
        while probe != root:
            if probe.is_symlink():
                return 'evidence may not traverse symlinks'
            probe = probe.parent
        path = raw.resolve()
        if not path.is_relative_to(root) or not path.is_file():
            return 'missing or escaped evidence/source file: ' + name
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            return 'stale evidence/source hash: ' + name
    return None

def validate_workflow(w, final=False, root=None):
    errors, warnings = [], []
    if not isinstance(w, dict) or type(w.get('schema_version')) is not int or w.get('schema_version') != 1:
        return {'errors': ['workflow must use schema_version 1'], 'warnings': []}
    if w.get('mode') not in ('studio', 'autopilot'):
        errors.append('workflow mode is invalid')
    if w.get('stage') not in STAGES:
        errors.append('workflow stage is invalid')
    stage = w.get('delivery_stage')
    if stage not in ('concept', 'prototype', 'production'):
        errors.append('delivery_stage is invalid')
    media = w.get('media')
    if not isinstance(media, list) or not media or any(not isinstance(m, str) or m not in MEDIA for m in media):
        errors.append('media must be a non-empty list of supported media')
        media = []
    elif len(set(media)) != len(media):
        errors.append('media cannot contain duplicates')
    for key in ('knowledge', 'research', 'metaphors', 'decisions', 'candidates', 'assets', 'evidence', 'artifact_sources', 'feedback', 'invalidated'):
        if not isinstance(w.get(key), list):
            errors.append(key + ' must be an array')
    selection = w.get('selection')
    if not isinstance(selection, dict):
        errors.append('selection must be an object')
        selection = {}
    selected = selection.get('status') in ('confirmed', 'delegated') and bool(selection.get('id')) and bool(selection.get('source'))
    if selection.get('status') not in ('open', 'proposed', 'confirmed', 'delegated'):
        errors.append('selection status is invalid')
    scope = w.get('scope')
    if not isinstance(scope, str) or scope not in ('greenfield', 'broad-redesign', 'system-extension', 'polish', 'focused-fix', 'critique-only'):
        errors.append('workflow scope is invalid')
    local = scope in ('focused-fix', 'critique-only')
    review_only = scope == 'critique-only'
    implementing = w.get('stage') == 'design' or (w.get('stage') == 'deliver' and stage != 'concept')
    if not local and w.get('mode') == 'studio' and implementing and not selected:
        errors.append('Studio implementation requires confirmed or delegated selection')
    if final and stage == 'production' and not local and not selected:
        errors.append('production requires a selected direction or recorded existing-system decision')
    evidence = w.get('evidence') if isinstance(w.get('evidence'), list) else []
    by_id = {}
    for item in evidence:
        if not isinstance(item, dict) or not isinstance(item.get('id'), str) or not item['id']:
            errors.append('evidence needs a non-empty id')
            continue
        if item['id'] in by_id:
            errors.append('duplicate evidence id: ' + item['id'])
        by_id[item['id']] = item
        if item.get('inspection') not in ('inspected', 'uninspected'):
            errors.append('evidence inspection must be explicit')
        if item.get('kind') not in ('render', 'playback', 'listening', 'test', 'source', 'review'):
            errors.append('evidence kind is invalid')
        failure = verify_file(root, item)
        if failure:
            errors.append(failure)
    sources = w.get('artifact_sources') if isinstance(w.get('artifact_sources'), list) else []
    for item in sources:
        failure = verify_file(root, item) if isinstance(item, dict) else 'artifact source must be an object'
        if failure:
            errors.append(failure)
    if final and not sources:
        errors.append('final review requires source-bound evidence')
    source_map = {item.get('path'): item.get('sha256') for item in sources if isinstance(item, dict) and isinstance(item.get('path'), str)}
    if len(source_map) != len(sources):
        errors.append('artifact source paths must be unique and well formed')
    if final:
        for item in by_id.values():
            if item.get('inspection') == 'inspected' and item.get('source_hashes') != source_map:
                errors.append('inspection is not bound to the current artifact sources: ' + item['id'])
    assets = w.get('assets') if isinstance(w.get('assets'), list) else []
    asset_ids = set()
    for asset in assets:
        if not isinstance(asset, dict) or not isinstance(asset.get('id'), str) or not asset['id']:
            errors.append('asset needs an id')
            continue
        if asset['id'] in asset_ids:
            errors.append('duplicate asset id: ' + asset['id'])
        asset_ids.add(asset['id'])
        asset_medium = asset.get('medium')
        if not isinstance(asset_medium, str) or asset_medium not in MEDIA | {'3d', 'animation', 'icon'}:
            errors.append('asset medium must be explicit: ' + asset['id'])
        if asset.get('status') not in ('ready', 'placeholder', 'omitted'):
            errors.append('asset status is invalid: ' + asset['id'])
        if type(asset.get('required')) is not bool:
            errors.append('asset required flag must be boolean')
        if not asset.get('purpose') or not asset.get('meaning'):
            errors.append('asset needs purpose and meaning: ' + asset['id'])
        if asset.get('rights') not in ('cleared', 'unknown', 'not-applicable'):
            errors.append('asset rights must be explicit')
        if asset.get('status') == 'placeholder' and (not asset.get('label') or not asset.get('replacement_brief')):
            errors.append('placeholder needs a label and replacement brief: ' + asset['id'])
        if final and stage == 'production' and not review_only:
            if asset.get('status') == 'placeholder' or (asset.get('required') and asset.get('status') != 'ready'):
                errors.append('production asset is unfinished: ' + asset['id'])
            if asset.get('status') != 'omitted' and asset.get('rights') != 'cleared':
                errors.append('production asset rights are not cleared: ' + asset['id'])
        if final and asset.get('status') in ('ready', 'placeholder'):
            ids = asset.get('evidence', [])
            if not isinstance(ids, list) or not ids or any(not isinstance(i, str) or i not in by_id or by_id[i].get('inspection') != 'inspected' for i in ids):
                errors.append('asset needs inspected integration evidence: ' + asset['id'])
            elif stage != 'concept' and asset.get('status') == 'ready':
                observed_kinds = {by_id[i].get('kind') for i in ids}
                if asset_medium in ('video', '3d', 'animation') and 'playback' not in observed_kinds:
                    errors.append('time-based asset requires playback evidence: ' + asset['id'])
                if asset_medium == 'audio' and 'listening' not in observed_kinds:
                    errors.append('audio asset requires listening evidence: ' + asset['id'])
    checks = w.get('checks')
    if not isinstance(checks, dict):
        errors.append('checks must be an object')
        checks = {}
    required = {'rendered', 'visual', 'medium'} if local else set(BASE_CHECKS)
    if any(m in ('web', 'native', 'component') for m in media) and w.get('scope') != 'critique-only':
        required.update(('functional', 'performance'))
    if final:
        for name in sorted(required):
            check = checks.get(name)
            if not isinstance(check, dict) or check.get('status') not in ('passed', 'skipped'):
                errors.append('required check is unresolved: ' + name)
                continue
            if check.get('status') == 'skipped':
                if name in ('rendered', 'visual') or not check.get('rationale'):
                    errors.append('check cannot be skipped without appropriate scope: ' + name)
            else:
                ids = check.get('evidence', [])
                if not isinstance(ids, list) or not ids or any(not isinstance(i, str) or i not in by_id or by_id[i].get('inspection') != 'inspected' for i in ids):
                    errors.append('check needs inspected evidence: ' + name)
        kinds = {e.get('kind') for e in by_id.values() if e.get('inspection') == 'inspected'}
        if not kinds.intersection({'render', 'playback', 'listening'}):
            errors.append('final review requires actual rendered or time-based media evidence')
        if 'audio' in media and 'listening' not in kinds:
            errors.append('audio requires actual listening evidence')
        if 'video' in media and 'playback' not in kinds and stage != 'concept':
            errors.append('video requires actual playback evidence')
        if w.get('invalidated'):
            errors.append('feedback invalidated evidence; recheck and clear invalidated entries with new proof')
    quality = w.get('quality')
    budget = w.get('budget')
    if not isinstance(quality, dict) or not isinstance(budget, dict):
        errors.append('quality and budget must be objects')
        return {'errors': errors, 'warnings': warnings}
    target = budget.get('target_score')
    if not number(target) or not 9 <= target <= 10:
        errors.append('target_score must be finite and between 9 and 10')
    if type(budget.get('max_cycles')) is not int or budget['max_cycles'] < 1:
        errors.append('max_cycles must be a positive integer')
    for key in ('severe_gaps', 'protected', 'cycles'):
        if not isinstance(quality.get(key), list):
            errors.append('quality.' + key + ' must be an array')
    if not isinstance(selection.get('protected'), list) or any(not isinstance(name, str) or not name.strip() for name in selection.get('protected', [])):
        errors.append('selection.protected must contain named qualities')
    score = quality.get('score')
    if score is not None and (not number(score) or not 0 <= score <= 10):
        errors.append('quality score must be finite and between 0 and 10')
    if final:
        if not number(score) or (not review_only and (not number(target) or score < target)):
            errors.append('quality target is unmet; budget exhaustion is not acceptance')
        if quality.get('severe_gaps') and not review_only:
            errors.append('serious quality gaps remain')
        protected = quality.get('protected')
        if not isinstance(protected, list) or any(not isinstance(p, dict) or (not review_only and p.get('status') != 'preserved') for p in protected):
            errors.append('protected qualities are regressed or unverified')
        required_protected = selection.get('protected', [])
        if isinstance(required_protected, list) and all(isinstance(name, str) for name in required_protected):
            reviewed = {p.get('name') for p in (protected or []) if isinstance(p, dict) and isinstance(p.get('name'), str)} if isinstance(protected, list) else set()
            for name in required_protected:
                if name not in reviewed:
                    errors.append('protected quality lacks an explicit review: ' + name)
        if quality.get('isolation') != 'independent':
            warnings.append('independent critic isolation was unavailable or unverified')
        dims = quality.get('dimensions')
        if not isinstance(dims, dict) or not dims or any(not number(v) or not 0 <= v <= 10 for v in dims.values()):
            errors.append('quality requires finite dimension scores')
    return {'errors': errors, 'warnings': warnings}

def advance(record, stage):
    if stage not in STAGES:
        raise ValueError('invalid stage')
    result = copy.deepcopy(record)
    result['workflow']['stage'] = stage
    validation = validate_workflow(result['workflow'])
    if validation['errors']:
        raise ValueError('; '.join(validation['errors']))
    return result

def feedback(record, text, kind, target, source, interpretation=''):
    if kind not in RETURN_STAGE or not text.strip() or not target.strip() or not source.strip():
        raise ValueError('feedback requires text, known kind, target and source')
    result = copy.deepcopy(record)
    w = result['workflow']
    w['feedback'].append({'text': text, 'kind': kind, 'target': target, 'source': source,
                          'interpretation': interpretation, 'scope': 'task'})
    w['stage'] = RETURN_STAGE[kind]
    w['invalidated'] = sorted(set(w.get('invalidated', [])) | set(w.get('checks', {})))
    for check in w.get('checks', {}).values():
        check['status'] = 'unverified'
    w['quality']['score'] = None
    if kind in ('brief', 'brand', 'direction'):
        w['selection']['status'] = 'proposed'
    return result

def next_review_action(quality, budget):
    score, target = quality.get('score'), budget.get('target_score', 9)
    preserved = quality.get('protected', [])
    if number(score) and number(target) and score >= target and not quality.get('severe_gaps') and all(isinstance(p, dict) and p.get('status') == 'preserved' for p in preserved):
        return 'verify-final-evidence'
    cycles = quality.get('cycles', [])
    if len(cycles) >= budget.get('max_cycles', 6):
        return 'unfinished-budget-exhausted'
    if len(cycles) >= 2:
        a, b = cycles[-2], cycles[-1]
        if a.get('gap') == b.get('gap') or (number(a.get('score')) and number(b.get('score')) and b['score'] - a['score'] < 0.25):
            return 'diagnose-and-change-approach'
    return 'repair-and-compare'

def atomic_write(path, value):
    path = Path(path).absolute()
    if any(parent.is_symlink() for parent in (path, *path.parents)):
        raise ValueError('refusing to overwrite through a symlink')
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix='.workflow-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            json.dump(value, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write('\n')
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    v = sub.add_parser('validate'); v.add_argument('record', type=Path); v.add_argument('--final', action='store_true'); v.add_argument('--project', type=Path)
    a = sub.add_parser('advance'); a.add_argument('record', type=Path); a.add_argument('stage', choices=STAGES)
    f = sub.add_parser('feedback'); f.add_argument('record', type=Path)
    for key in ('text', 'kind', 'target', 'source'):
        f.add_argument('--' + key, required=True)
    f.add_argument('--interpretation', default='')
    args = p.parse_args()
    try:
        record = json.loads(args.record.read_text(encoding='utf-8'))
        if args.command == 'validate':
            result = validate_workflow(record.get('workflow'), args.final, args.project)
            print(json.dumps(result, indent=2)); return 1 if result['errors'] else 0
        result = advance(record, args.stage) if args.command == 'advance' else feedback(record, args.text, args.kind, args.target, args.source, args.interpretation)
        atomic_write(args.record, result)
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print('discovery_tool: ' + str(exc), file=sys.stderr); return 2

if __name__ == '__main__':
    raise SystemExit(main())
