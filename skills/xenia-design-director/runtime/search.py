"""Deterministic, rights-aware reference and candidate search primitives."""
from __future__ import annotations

import itertools
import random
import re
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence


class SearchError(ValueError):
    pass


@dataclass(frozen=True)
class ReferenceEntry:
    id: str
    medium: str
    mechanism: str
    tags: tuple[str, ...]
    source: str
    rights: str

    @property
    def production_allowed(self) -> bool:
        return self.rights in {"owned", "licensed"}

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.id, "medium": self.medium, "mechanism": self.mechanism,
                "tags": list(self.tags), "source": self.source, "rights": self.rights,
                "production_allowed": self.production_allowed}


def build_reference_index(entries: Iterable[Mapping[str, Any]]) -> list[ReferenceEntry]:
    result = []
    seen: set[str] = set()
    for row in entries:
        required = ("id", "medium", "mechanism", "tags", "source", "rights")
        if any(key not in row for key in required): raise SearchError("reference entry missing required field")
        if any(not isinstance(row[field], str) or not row[field].strip() for field in ("id", "medium", "mechanism", "source")): raise SearchError("reference text fields must be nonempty strings")
        if row["id"] in seen: raise SearchError("reference ids must be unique nonempty text")
        if row["rights"] not in {"owned", "licensed", "unknown"}: raise SearchError("invalid rights value")
        if not isinstance(row["tags"], (list, tuple)) or not all(isinstance(x, str) for x in row["tags"]): raise SearchError("tags must be strings")
        seen.add(row["id"])
        result.append(ReferenceEntry(row["id"], str(row["medium"]), str(row["mechanism"]), tuple(row["tags"]), str(row["source"]), row["rights"]))
    return sorted(result, key=lambda x: x.id)


def _tokens(value: str) -> set[str]:
    return set(re.findall(r"[\w]+", value.casefold()))


def lexical_retrieve(index: Iterable[ReferenceEntry | Mapping[str, Any]], query: str, *, limit: int | None = None,
                     production_only: bool = False) -> list[ReferenceEntry]:
    entries = list(index)
    if entries and isinstance(entries[0], Mapping): entries = build_reference_index(entries)  # type: ignore[arg-type]
    wanted = _tokens(query)
    scored = []
    for entry in entries:  # type: ignore[union-attr]
        if production_only and not entry.production_allowed: continue
        text = " ".join((entry.id, entry.medium, entry.mechanism, *entry.tags, entry.source))
        overlap = len(wanted & _tokens(text))
        if overlap: scored.append((-overlap, entry.id, entry))
    scored.sort(key=lambda x: (x[0], x[1]))
    result = [row[2] for row in scored]
    return result if limit is None else result[:max(0, limit)]


def sample_candidates(axes: Mapping[str, Sequence[Any]], *, seed: int, count: int = 64) -> list[dict[str, Any]]:
    if not axes or any(not isinstance(name, str) or not name or not values for name, values in axes.items()): raise SearchError("axes must be nonempty with nonempty finite values")
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 64: raise SearchError("count must be an integer from 1 to 64")
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2**64: raise SearchError("seed must be an unsigned 64-bit integer")
    names = sorted(axes)
    total = 1
    for name in names:
        values = axes[name]
        if isinstance(values, (str, bytes)): raise SearchError("axis values must be finite sequences")
        if any(not isinstance(value, str) or not value.strip() for value in values): raise SearchError("axis values must be nonempty strings")
        if len(set(values)) != len(values): raise SearchError("axis values must be unique")
        total *= len(values)
    if total > 100_000 or count > total: raise SearchError("candidate count exceeds bounded Cartesian pool")
    pool = [dict(zip(names, values)) for values in itertools.product(*(axes[name] for name in names))]
    rng = random.Random(seed)
    rng.shuffle(pool)
    # Cover distinct values before spending the remaining budget on combinations.
    # Randomized tie order keeps replay deterministic without always choosing the
    # lexically first treatment. This measures categorical coverage, not taste.
    seen = {name: set() for name in names}
    chosen = []
    while len(chosen) < count:
        best_index, best_gain = 0, -1
        for index, candidate in enumerate(pool):
            gain = sum(candidate[name] not in seen[name] for name in names)
            if gain > best_gain:
                best_index, best_gain = index, gain
            if gain == len(names):
                break
        candidate = pool.pop(best_index)
        chosen.append(candidate)
        for name in names:
            seen[name].add(candidate[name])
        if all(len(seen[name]) == len(axes[name]) for name in names):
            chosen.extend(pool[:count-len(chosen)])
            break
    return chosen


def _signature(candidate: Mapping[str, Any], dimensions: Sequence[str]) -> tuple[Any, ...]:
    return tuple(candidate.get(name) for name in dimensions)


def choose_maximin(pool: Sequence[Mapping[str, Any]], *, weights: Mapping[str, float] | None = None, count: int = 6,
                   dimensions: Sequence[str] | None = None) -> list[dict[str, Any]]:
    if not pool or isinstance(count, bool) or not isinstance(count, int) or count < 1 or count > len(pool): raise SearchError("invalid selection count")
    dims = list(dimensions or sorted(pool[0]))
    if any(dim not in candidate for candidate in pool for dim in dims): raise SearchError("candidate is missing a selected dimension")
    ws = {dim: 1.0 for dim in dims}; ws.update(weights or {})
    import math
    if any(key not in dims for key in ws) or any(dim not in ws or isinstance(ws[dim], bool) or not isinstance(ws[dim], (int, float)) or not math.isfinite(ws[dim]) or ws[dim] < 0 for dim in dims): raise SearchError("weights must be finite nonnegative values for known dimensions")
    if sum(ws.values()) <= 0: raise SearchError("at least one weight must be positive")
    unique = []; seen = set()
    for candidate in pool:
        key = _signature(candidate, dims)
        if key not in seen: seen.add(key); unique.append(dict(candidate))
    if count > len(unique): raise SearchError("selection count exceeds unique candidates")
    selected = [unique[0]]
    while len(selected) < count:
        def score(candidate):
            distances = []
            for chosen in selected:
                distances.append(sum(ws[d] for d in dims if candidate.get(d) != chosen.get(d)))
            return min(distances), tuple(str(candidate.get(d)) for d in dims)
        selected.append(max((candidate for candidate in unique if candidate not in selected), key=score))
    return selected


def mutate_candidate(parent: Mapping[str, Any], *, axis: str, values: Sequence[Any], seed: int,
                      protected: Iterable[str] = (), round: int = 1, max_rounds: int = 2) -> dict[str, Any]:
    if round < 1 or round > max_rounds or max_rounds > 2: raise SearchError("mutation rounds are bounded to two")
    protected_set = set(protected)
    if axis not in parent: raise SearchError("mutation axis is not present")
    if axis in protected_set: raise SearchError("protected axis cannot be mutated")
    if not values: raise SearchError("mutation values cannot be empty")
    choices = [value for value in values if value != parent.get(axis)]
    if not choices: raise SearchError("mutation has no change")
    child = dict(parent); child[axis] = random.Random(seed).choice(choices)
    return {"candidate": child, "parent": dict(parent), "axis": axis, "seed": seed,
            "round": round, "protected": sorted(protected_set)}


def search(axes: Mapping[str, Sequence[Any]], *, seed: int, count: int = 64,
           weights: Mapping[str, float] | None = None, protected: Iterable[str] = ()) -> dict[str, Any]:
    pool = sample_candidates(axes, seed=seed, count=count)
    selected = choose_maximin(pool, weights=weights, count=min(6, len(pool)))
    return {"pool": pool, "selected": selected, "six_selected": selected,
            "render_candidates": selected[:3], "three_render_candidates": selected[:3],
            "lineage": [{"candidate": item, "parent": None, "seed": seed} for item in selected],
            "production_allowed": False, "protected": sorted(set(protected))}
