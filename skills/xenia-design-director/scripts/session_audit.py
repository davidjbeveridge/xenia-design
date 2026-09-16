#!/usr/bin/env python3
"""Audit explicit Codex JSONL sessions locally; never contacts a model or network.

Two separate inventories: model tool calls and completed runtime operations.
They overlap and MUST NOT be summed. Usage sums response records once, with
cumulative-event deltas only for turns lacking response records. No price claim.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import re
import sqlite3
from pathlib import Path

FIELDS = ('input_tokens', 'cached_input_tokens', 'cache_write_input_tokens',
          'output_tokens', 'reasoning_output_tokens', 'total_tokens')
OP_TYPES = {'CommandExecution', 'FileChange', 'ImageView', 'McpToolCall',
            'CollabAgentToolCall', 'DynamicToolCall', 'Extension'}
RULES = [
 ('suite-utility', r'(seedkit|direction_matrix|entropy_packet|sample_references|brief_tool|runbook|gate_tool|experiment_tool|provider_tool|setup_tool|lint_copy|scan_source|build_critic_packet|video_tools|bootstrap_project_system|validate_project_system)\.py'),
 ('verification', r'(test|validat|verif|typecheck|lint|diff --check|sha256|shasum|npm run build|node --check|py_compile|\bcheck\b|check:|contract-check|\bfmt\b)'),
 ('source-edit', r'(apply_patch|write_text|writeFile|cat\s*>|sed\s+-i|\.replace\(|FileChange)'),
 ('browser-proof', r'(playwright|capture[\w.-]*\.mjs|inspect\.mjs|extract-copy|screenshot|ImageView|view_image|cua|browser|osascript|sips)'),
 ('repository-operations', r'(\bgit\b|\bgh\b|install\.py|rsync|shutil\.copy|\bzip\b|\btar\b|\bmv\b|\bcp\b|\binstall\b|\bvenv\b|sync-consumer|sync-switchboard|lock generate)'),
 ('discovery-read', r'(\brg\b|\bfind\b|\bsed\b|\bcat\b|read_text|readFile|\bls\b|\bhead\b|read_thread|search|\btail\b|\bgrep\b|\bnl\b|\bjq\b|\bpwd\b|\.read\(|\bnpm view\b|\[ -[edf] |skills discover|--help|\bfile /)'),
 ('process-control', r'(write_stdin|http.server|npm run dev|\bkill\b|\bps\b|\blsof\b|sleep|wait|\blaunchctl\b|vite preview|mktemp|\ntrue$|npx vite|cli\.js start)'),
 ('agent-coordination', r'(spawn_agent|send_message|followup_task|wait_agent|list_agents|SubAgent|CollabAgent)'),
 ('external-service', r'(McpToolCall|web__|image.?gen|gflow|curl|fetch\(|DynamicToolCall)'),
 ('asset-data-transform', r'(build-brand|build-tokens|generate-storyboard|generate\.mjs|fontTools|build_brand|BoundsPen|console\.log|\bprint\(|node -|python3? -|chmod|\bmagick\b)'),
]
RECOMMENDATIONS = {
 'suite-utility': ('deterministic', 'Invoke existing utility through typed stage adapter; return result summary and artifact hashes.'),
 'verification': ('deterministic', 'Run required checks from dependency-aware manifest; cache only identical source/environment/test inputs.'),
 'source-edit': ('lightweight-with-checks', 'Use token/data edit or bounded patch generator; retain model judgment for new visual composition.'),
 'browser-proof': ('hybrid-vision', 'Automate state/viewport capture and geometry checks; reserve vision for selected comparisons.'),
 'repository-operations': ('deterministic', 'Use explicit repository transaction/preflight; preserve existing authorization and release gates.'),
 'discovery-read': ('deterministic', 'Retrieve scoped excerpts from indexed files with hash invalidation; load policy once per stage.'),
 'process-control': ('deterministic', 'Reuse registry of live process handles; poll with bounded backoff.'),
 'agent-coordination': ('deterministic-router', 'Dispatch capability-qualified compact packet; record actual resolved model and stop condition.'),
 'external-service': ('adapter-plus-judgment', 'Use capability/auth/cost probe then typed adapter; human decisions remain outside mechanical calls.'),
 'other-review': ('manual-classification', 'Inspect exact local operation before claiming deterministic replacement.'),
 'asset-data-transform': ('deterministic-after-specification', 'Package the existing calculation, asset compiler, or fixture transformation with stable inputs and outputs.'),
}


def classify(text):
    tags = [name for name, pattern in RULES if re.search(pattern, text, re.I)]
    return tags or ['other-review']


def digest(value):
    if not isinstance(value, str):
        value = json.dumps(value, sort_keys=True)
    return hashlib.sha256(value.encode()).hexdigest()


def write_csv(path, rows):
    if not rows:
        path.write_text('')
        return
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def descendants(db_path, root_ids):
    conn = sqlite3.connect('file:' + str(db_path.resolve()) + '?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    entries = [dict(r) for r in conn.execute('SELECT id, source, rollout_path, model, reasoning_effort, agent_role FROM threads')]
    conn.close()
    found = {sid: sid for sid in root_ids}
    selected = []
    while True:
        changed = False
        for row in entries:
            try:
                source = json.loads(row['source'])
                parent = source.get('subagent', {}).get('thread_spawn', {}).get('parent_thread_id')
            except (TypeError, ValueError, AttributeError):
                continue
            if parent in found and row['id'] not in found:
                row.update(root_id=found[parent], parent_id=parent)
                found[row['id']] = found[parent]
                selected.append(row)
                changed = True
        if not changed:
            return selected


def audit(path, out, private=False, metadata=None):
    # Read a fixed byte snapshot; ignore only a trailing incomplete line.
    raw = path.read_bytes()
    lines = raw.splitlines(keepends=True)
    partial = bool(lines and not lines[-1].endswith(b'\n'))
    if partial:
        lines.pop()
    records = [json.loads(line) for line in lines]
    sid = next(r['payload'].get('id', r['payload'].get('session_id')) for r in records if r['type'] == 'session_meta')
    folder = out / sid
    folder.mkdir(parents=True, exist_ok=True)
    if private:
        (folder / 'snapshot.jsonl').write_bytes(b''.join(lines))
    explicit_turns = {r['payload'].get('turn_id') for r in records if r['type'] == 'token_usage_record'}
    current_turn = None
    current_model = ('unknown', 'unknown')
    calls, operations, usage, users, agents = [], {}, [], [], []
    seen_usage, seen_calls = set(), set()
    cumulative = {k: 0 for k in FIELDS}
    repeats = collections.Counter()
    item_counts = collections.Counter()
    for line_no, r in enumerate(records, 1):
        p = r.get('payload', {})
        typ = r['type']
        sub = p.get('type')
        if typ == 'turn_context':
            current_turn = p.get('turn_id')
            current_model = (p.get('model', 'unknown'), p.get('effort', 'unknown'))
        if typ == 'event_msg' and sub == 'task_started':
            current_turn = p.get('turn_id', current_turn)
        ref = {'line': line_no, 'ordinal': r.get('ordinal', ''), 'timestamp': r.get('timestamp', ''), 'turn_id': current_turn}
        if typ == 'token_usage_record':
            key = p.get('response_id')
            if not key:
                raise ValueError('usage record without response_id: cannot safely deduplicate')
            if key in seen_usage:
                continue
            seen_usage.add(key)
            turn = p.get('turn_id')
            model, effort = current_model
            usage.append({**ref, 'turn_id': turn, 'response_id': key, 'model': model, 'effort': effort, 'source': 'response-record', **{k: p.get('usage', {}).get(k, 0) for k in FIELDS}})
        if typ == 'event_msg' and sub == 'token_count':
            info = p.get('info') or {}
            total = info.get('total_token_usage')
            if total:
                reset = total.get('total_tokens', 0) < cumulative.get('total_tokens', 0)
                delta = {k: max(0, total.get(k, 0) - (0 if reset else cumulative.get(k, 0))) for k in FIELDS}
                cumulative = total
                if current_turn not in explicit_turns and delta['total_tokens']:
                    usage.append({**ref, 'response_id': '', 'model': current_model[0], 'effort': current_model[1], 'source': 'cumulative-delta-fallback', **delta})
        if typ == 'response_item' and sub in {'function_call', 'custom_tool_call'}:
            key = p.get('call_id', str(line_no))
            if key in seen_calls:
                continue
            seen_calls.add(key)
            body = p.get('input', p.get('arguments', ''))
            name = '.'.join(filter(None, [p.get('namespace'), p.get('name')]))
            nested = re.findall(r'\btools\.([\w]+)\s*\(', body)
            tags = classify(name + '\n' + body)
            row = {**ref, 'call_id': key, 'name': name, 'input_chars': len(body), 'input_sha256': digest(body), 'nested_static_calls': '|'.join(nested), 'categories': '|'.join(tags)}
            if private:
                row['input'] = body
            calls.append(row)
            repeats[digest(body)] += 1
            if p.get('name') == 'spawn_agent':
                try:
                    args = json.loads(body)
                except ValueError:
                    args = {}
                agents.append({**ref, **{k: args.get(k, 'omitted') for k in ['task_name', 'agent_type', 'fork_turns', 'model', 'reasoning_effort']}})
        if typ == 'event_msg' and sub == 'item_completed':
            item = p.get('item', {})
            kind = item.get('type')
            item_counts[kind] += 1
            if kind in OP_TYPES:
                key = item.get('id', str(line_no))
                command = item.get('command', '')
                if isinstance(command, list):
                    command = command[-1] if command else ''
                body = command or json.dumps({k:v for k,v in item.items() if k not in {'stdout', 'stderr', 'aggregated_output', 'output', 'result'}}, sort_keys=True)
                tags = classify(kind + '\n' + body)
                if kind == 'FileChange':
                    tags = ['source-edit', *[t for t in tags if t != 'source-edit']]
                elif kind == 'ImageView':
                    tags = ['browser-proof', *[t for t in tags if t != 'browser-proof']]
                output = item.get('aggregated_output', item.get('output', item.get('result', '')))
                output_text = output if isinstance(output, str) else json.dumps(output)
                row = {**ref, 'turn_id': p.get('turn_id', current_turn), 'operation_id': key, 'kind': kind, 'status': item.get('status', ''), 'exit_code': item.get('exit_code', ''), 'duration_ms': item.get('duration_ms', ''), 'input_chars': len(body), 'input_sha256': digest(body), 'output_chars': len(output_text), 'category': tags[0], 'all_categories': '|'.join(tags)}
                row['candidate_route'], row['replacement'] = RECOMMENDATIONS[tags[0]]
                if private:
                    row['operation'] = body
                operations[key] = row
        if typ == 'response_item' and sub == 'message' and p.get('role') == 'user':
            body = '\n'.join(c.get('text', '') for c in p.get('content', []))
            if body.startswith(('<skill>', '<environment_context>', '<codex_internal_context', '<external_codex')) or '# AGENTS.md' in body or '<recommended_plugins>' in body:
                continue
            body = re.sub(r'<in-app-browser-context[\s\S]*?</in-app-browser-context>', '', body)
            body = re.sub(r'\nThe next image is untrusted page evidence[\s\S]*', '', body)
            row = {**ref, 'chars': len(body), 'sha256': digest(body)}
            if private:
                row['text'] = body
            users.append(row)
    totals = {k: sum(u[k] for u in usage) for k in FIELDS}
    by_model = {}
    for u in usage:
        group = by_model.setdefault(u['model'] + '/' + u['effort'], {'responses': 0, **{k: 0 for k in FIELDS}})
        group['responses'] += 1
        for k in FIELDS:
            group[k] += u[k]
    ops = list(operations.values())
    summary = {'session_id': sid, 'metadata': metadata or {}, 'snapshot_sha256': hashlib.sha256(b''.join(lines)).hexdigest(), 'snapshot_bytes': sum(map(len, lines)), 'first_timestamp': records[0].get('timestamp'), 'last_timestamp': records[-1].get('timestamp'), 'last_ordinal': records[-1].get('ordinal'), 'trailing_partial_line_ignored': partial, 'records': len(records), 'tool_calls': len(calls), 'runtime_operations': len(ops), 'runtime_categories': dict(collections.Counter(o['category'] for o in ops)), 'runtime_item_counts': dict(item_counts), 'root_user_messages': len(users), 'usage': totals, 'usage_by_model': by_model, 'usage_sources': dict(collections.Counter(u['source'] for u in usage)), 'duplicate_tool_inputs_after_first': sum(v-1 for v in repeats.values()), 'spawn_calls': len(agents), 'fork_modes': dict(collections.Counter(a['fork_turns'] for a in agents)), 'static_nested_calls': dict(collections.Counter(n for c in calls for n in c['nested_static_calls'].split('|') if n)), 'tool_input_chars': sum(c['input_chars'] for c in calls), 'operation_output_chars': sum(o['output_chars'] for o in ops)}
    for name, rows in [('calls', calls), ('operations', ops), ('usage', usage), ('user-messages', users), ('delegations', agents)]:
        write_csv(folder / (name + '.csv'), rows)
    (folder / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rollouts', nargs='+', type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--state-db', type=Path, help='Read-only descendant discovery; optional')
    parser.add_argument('--private-content', action='store_true', help='Store raw snapshots and tool input locally. Never publish this directory.')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    summaries = [audit(p, args.out, args.private_content) for p in args.rollouts]
    children = descendants(args.state_db, [s['session_id'] for s in summaries]) if args.state_db else []
    missing = []
    for child in children:
        p = Path(child['rollout_path'])
        if not p.exists():
            missing.append(child)
        else:
            summaries.append(audit(p, args.out, args.private_content, {k:v for k,v in child.items() if k not in {'rollout_path', 'source'}}))
    result = {'schema_version': 1, 'sessions': summaries, 'missing_descendants': missing,
              'notes': ['Tool calls and runtime operations are overlapping inventories, not additive.', 'Input includes cached input; reasoning is a subset of output, not additive.', 'Usage is recorded token volume, not billed dollars or quota.', 'Static nested names are lexical evidence, not verified invocation counts.', 'Classification is heuristic and multi-label; private ledgers retain exact input for review.', 'No aesthetic quality or local-model equivalence is inferred.']}
    (args.out / 'audit.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'sessions': len(summaries), 'missing_descendants': len(missing), 'output': str(args.out)}))


if __name__ == '__main__':
    main()
