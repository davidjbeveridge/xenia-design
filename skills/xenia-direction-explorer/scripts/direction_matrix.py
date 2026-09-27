#!/usr/bin/env python3
"""Seed a broad pool and select distinct concept skeletons, not just unique rows."""
from __future__ import annotations
import argparse
import hashlib
import json
import random
import secrets
import sys
from pathlib import Path

AXES_PATH = Path(__file__).resolve().parents[1] / 'assets' / 'direction-axes.json'
MEANINGFUL = ('premise', 'content_opening', 'composition', 'audience_role', 'metaphor_strategy', 'media_strategy', 'interaction_model', 'continuity')

def seeded_rng(seed):
    used = seed if seed is not None else secrets.token_hex(16)
    return random.Random(int.from_bytes(hashlib.sha256(used.encode()).digest(), 'big')), used

def parse_assignment(value):
    if '=' not in value:
        raise argparse.ArgumentTypeError('expected axis=value')
    key, item = (part.strip() for part in value.split('=', 1))
    if not key or not item:
        raise argparse.ArgumentTypeError('expected non-empty axis=value')
    return key, item

def load_axes():
    data = json.loads(AXES_PATH.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or not data:
        raise ValueError('axes must be a non-empty object')
    for key, values in data.items():
        if not isinstance(values, list) or not values or not all(isinstance(v, str) and v for v in values) or len(set(values)) != len(values):
            raise ValueError('axis must contain unique non-empty strings: ' + key)
    return data

def distance(a, b, keys):
    return sum(a[key] != b[key] for key in keys)

def generate(count, seed, locks, excludes, pool_size=None, min_distance=None):
    if type(count) is not int or not 1 <= count <= 100:
        raise ValueError('count must be between 1 and 100')
    axes = load_axes()
    locked, excluded = {}, {}
    for key, value in locks:
        if key in locked and locked[key] != value:
            raise ValueError('conflicting locks for ' + key)
        locked[key] = value
    for key, value in excludes:
        excluded.setdefault(key, set()).add(value)
    for key, value in [*locks, *excludes]:
        if key not in axes or value not in axes[key]:
            raise ValueError('unknown axis or value: ' + key + '=' + value)
    choices = {}
    for key, values in axes.items():
        if key in locked and locked[key] in excluded.get(key, set()):
            raise ValueError('locked value is excluded: ' + key)
        choices[key] = [locked[key]] if key in locked else [v for v in values if v not in excluded.get(key, set())]
        if not choices[key]:
            raise ValueError('all values excluded for ' + key)
    size = pool_size if pool_size is not None else max(48, count * 12)
    if type(size) is not int or not count <= size <= 5000:
        raise ValueError('pool-size must be between count and 5000')
    keys = [key for key in MEANINGFUL if key in choices]
    variable = sum(len(choices[key]) > 1 for key in keys)
    minimum = min(3, variable) if min_distance is None else min_distance
    if type(minimum) is not int or minimum < 0 or minimum > len(keys):
        raise ValueError('invalid min-distance')
    if count > 1 and minimum > variable:
        raise ValueError('min-distance is impossible under the locks')
    rng, used = seeded_rng(seed)
    pool, seen = [], set()
    for _ in range(size * 50):
        row = {key: rng.choice(values) for key, values in choices.items()}
        signature = tuple(row.values())
        if signature not in seen:
            pool.append(row)
            seen.add(signature)
        if len(pool) >= size:
            break
    if len(pool) < count:
        raise ValueError('not enough unique candidates under the constraints')
    selected = [pool.pop(0)]
    while len(selected) < count:
        best = max(range(len(pool)), key=lambda i: min(distance(pool[i], old, keys) for old in selected))
        candidate = pool[best]
        if min(distance(candidate, old, keys) for old in selected) < minimum:
            raise ValueError('sampled pool cannot meet min-distance; expand the pool or revise constraints explicitly')
        selected.append(pool.pop(best))
    return {'seed': used, 'count': count, 'axis_order': list(axes), 'locks': locked,
            'excludes': {k: sorted(v) for k, v in excluded.items()},
            'bank_sha256': hashlib.sha256(AXES_PATH.read_bytes()).hexdigest(),
            'sampling_version': 2, 'pool_count': len(selected) + len(pool),
            'distance_axes': keys, 'min_distance': minimum,
            'directions': [dict(id=f'direction-{i + 1:02d}', **row) for i, row in enumerate(selected)],
            'candidate_pool': pool,
            'limitations': ['Distance measures axis coverage, not semantic originality or aesthetic quality.']}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--count', type=int, default=6)
    p.add_argument('--seed')
    p.add_argument('--pool-size', type=int)
    p.add_argument('--min-distance', type=int)
    p.add_argument('--lock', action='append', type=parse_assignment, default=[])
    p.add_argument('--exclude', action='append', type=parse_assignment, default=[])
    p.add_argument('--format', choices=['json', 'text'], default='json')
    args = p.parse_args()
    try:
        data = generate(args.count, args.seed, args.lock, args.exclude, args.pool_size, args.min_distance)
    except (ValueError, OSError) as exc:
        print('direction_matrix: ' + str(exc), file=sys.stderr)
        return 2
    if args.format == 'json':
        print(json.dumps(data, indent=2, sort_keys=True))
    else:
        print('seed=' + data['seed'], file=sys.stderr)
        for row in data['directions']:
            print(row['id'])
            for key in data['axis_order']:
                print(f'  {key}: {row[key]}')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
