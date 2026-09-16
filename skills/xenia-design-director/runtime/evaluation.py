"""Offline, denominator-preserving evaluation matrix and honest summaries.

This module deliberately reports evidence; it does not turn an efficiency scalar
into a quality or release claim. It performs no model calls or benchmark runs.
"""
from __future__ import annotations

import math
import random
from collections import defaultdict
from typing import Any, Mapping, Sequence


class EvaluationError(ValueError):
    pass


PRIMARY_ROUTES = ("baseline_frontier", "new_terra_luna")
_RUN_STATUSES = {"success", "failed", "timeout"}
_SCORES = {0.0, 0.5, 1.0}


def _finite_nonnegative(value: Any, field: str, *, integer: bool = False) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise EvaluationError(f"{field} must be a nonnegative {'integer' if integer else 'number'}")
    if not math.isfinite(value) or value < 0 or (integer and not isinstance(value, int)):
        raise EvaluationError(f"{field} must be a nonnegative {'integer' if integer else 'finite number'}")


def _manifest_budget(manifest: Mapping[str, Any]) -> tuple[float, int]:
    budget = manifest.get("task_budget")
    if not isinstance(budget, Mapping):
        raise EvaluationError("manifest needs task_budget")
    seconds = budget.get("max_active_seconds")
    repairs = budget.get("max_repair_cycles")
    _finite_nonnegative(seconds, "task_budget.max_active_seconds")
    _finite_nonnegative(repairs, "task_budget.max_repair_cycles", integer=True)
    if seconds == 0:
        raise EvaluationError("task_budget.max_active_seconds must be positive")
    return float(seconds), repairs


def _task_ids(manifest: Mapping[str, Any]) -> list[str]:
    tasks = manifest.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        raise EvaluationError("manifest needs nonempty tasks")
    ids = [task.get("id") for task in tasks if isinstance(task, Mapping)]
    if len(ids) != len(tasks) or any(not isinstance(task_id, str) or not task_id for task_id in ids):
        raise EvaluationError("every task needs a nonempty id")
    if len(set(ids)) != len(ids):
        raise EvaluationError("task ids must be unique")
    return ids


def expand_matrix(manifest: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Expand only the manifest's declared runs, rejecting ambiguous matrices."""
    task_ids = _task_ids(manifest)
    tasks = manifest["tasks"]
    seeds = manifest.get("seeds")
    routes = manifest.get("routes")
    _manifest_budget(manifest)
    if not isinstance(seeds, list) or not seeds or len(set(seeds)) != len(seeds):
        raise EvaluationError("manifest seeds must be a nonempty unique list")
    if not isinstance(routes, Mapping) or not routes:
        raise EvaluationError("manifest needs routes")

    result: list[dict[str, Any]] = []
    for route, config in routes.items():
        if not isinstance(route, str) or not route or not isinstance(config, Mapping):
            raise EvaluationError("route names and configurations must be valid")
        task_selector = config.get("tasks")
        if task_selector == "all":
            allowed_tasks = tasks
        elif task_selector == "smoke":
            allowed_tasks = [task for task in tasks if task.get("smoke")]
        elif isinstance(task_selector, list) and all(item in task_ids for item in task_selector):
            lookup = {task["id"]: task for task in tasks}
            allowed_tasks = [lookup[item] for item in task_selector]
        else:
            raise EvaluationError(f"route {route} has invalid task selection")
        seed_selector = config.get("seeds")
        allowed_seeds = seeds if seed_selector == "all" else seed_selector
        if not isinstance(allowed_seeds, list) or not allowed_seeds or any(item not in seeds for item in allowed_seeds):
            raise EvaluationError(f"route {route} has invalid seed selection")
        if len(set(allowed_seeds)) != len(allowed_seeds):
            raise EvaluationError(f"route {route} repeats a seed")
        route_rows = [
            {"run_id": f"{route}:{task['id']}:{seed}", "route": route, "task_id": task["id"], "seed": seed}
            for task in allowed_tasks for seed in allowed_seeds
        ]
        max_runs = config.get("max_runs")
        if max_runs is not None and (isinstance(max_runs, bool) or not isinstance(max_runs, int) or max_runs != len(route_rows)):
            raise EvaluationError(f"route {route} max_runs does not match its matrix")
        result.extend(route_rows)
    if len(result) > 150:
        raise EvaluationError("evaluation matrix exceeds 150 runs")
    if len({row["run_id"] for row in result}) != len(result):
        raise EvaluationError("evaluation matrix has duplicate route/task/seed identities")
    return result


def _validate_evidence_hashes(hashes: Any) -> None:
    if not isinstance(hashes, list) or not hashes:
        raise EvaluationError("evidence_hashes must be a nonempty list")
    if len(set(hashes)) != len(hashes):
        raise EvaluationError("evidence hashes must be unique within a run")
    for digest in hashes:
        if not isinstance(digest, str) or len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest.lower()):
            raise EvaluationError("evidence hashes must be SHA-256 hex digests")


def validate_run(record: Mapping[str, Any], manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Validate one observed attempt, including failed and timed-out attempts."""
    required = {
        "run_id", "route", "task_id", "seed", "status", "actual_model_digest", "usage",
        "latency_seconds", "roundtrip_count", "mechanical_flag", "mechanical_call_count",
        "active_seconds", "repair_cycles", "evidence_hashes", "protected_regressions",
    }
    if not isinstance(record, Mapping) or not required <= set(record):
        raise EvaluationError("run record missing required fields")
    matrix = {row["run_id"]: row for row in expand_matrix(manifest)}
    expected = matrix.get(record["run_id"])
    if expected is None or any(record[key] != expected[key] for key in ("route", "task_id", "seed")):
        raise EvaluationError("run identity does not match manifest")
    if record["status"] not in _RUN_STATUSES:
        raise EvaluationError("invalid run status")
    digest = record["actual_model_digest"]
    if digest is not None and (not isinstance(digest, str) or not digest):
        raise EvaluationError("actual_model_digest must be a nonempty string or null")
    availability = record.get("actual_model_available")
    if "actual_model_available" in record and availability not in {True, False, None}:
        raise EvaluationError("actual_model_available must be boolean or null")
    if availability is False and digest is not None:
        raise EvaluationError("unavailable actual model cannot have a digest")
    usage = record["usage"]
    if usage is not None:
        if not isinstance(usage, Mapping):
            raise EvaluationError("usage must be object or null")
        if any("price" in str(key).lower() or "cost" in str(key).lower() for key in usage):
            raise EvaluationError("usage records tokens, never price or cost")
        for name, value in usage.items():
            if value is not None:
                _finite_nonnegative(value, f"usage.{name}")
    _finite_nonnegative(record["latency_seconds"], "latency_seconds")
    _finite_nonnegative(record["roundtrip_count"], "roundtrip_count", integer=True)
    _finite_nonnegative(record["mechanical_call_count"], "mechanical_call_count", integer=True)
    if not isinstance(record["mechanical_flag"], bool):
        raise EvaluationError("mechanical_flag must be boolean")
    if record["mechanical_flag"] != (record["mechanical_call_count"] > 0):
        raise EvaluationError("mechanical_flag must match mechanical_call_count")
    budget_seconds, budget_repairs = _manifest_budget(manifest)
    _finite_nonnegative(record["active_seconds"], "active_seconds")
    _finite_nonnegative(record["repair_cycles"], "repair_cycles", integer=True)
    if record["active_seconds"] > budget_seconds or record["repair_cycles"] > budget_repairs:
        raise EvaluationError("run exceeded the fixed task budget")
    _validate_evidence_hashes(record["evidence_hashes"])
    if not isinstance(record["protected_regressions"], list) or any(not isinstance(item, str) or not item for item in record["protected_regressions"]):
        raise EvaluationError("protected_regressions must be a list of nonempty strings")
    return dict(record)


def _mean(values: Sequence[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _route_counts(rows: Sequence[Mapping[str, Any]], expected: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    observed = len(rows)
    failures = sum(row["status"] == "failed" for row in rows)
    timeouts = sum(row["status"] == "timeout" for row in rows)
    successes = sum(row["status"] == "success" for row in rows)
    return {
        "expected": len(expected), "observed": observed, "missing": len(expected) - observed,
        "successes": successes, "failures": failures, "timeouts": timeouts,
        "success_rate": successes / len(expected) if expected else None,
        "complete": observed == len(expected),
    }


def summarize_results(records: Sequence[Mapping[str, Any]], manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Summarize primary efficiency without making optional local routes blocking.

    A complete numerical primary matrix can only qualify mechanical and success
    checks. Preference, user review, and evidence assessment remain separate
    required gates, so ``qualified`` always remains false here.
    """
    expected = expand_matrix(manifest)
    expected_by_route: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in expected:
        expected_by_route[row["route"]].append(row)
    seen: set[str] = set()
    evidence_seen: set[str] = set()
    valid: list[dict[str, Any]] = []
    for record in records:
        row = validate_run(record, manifest)
        if row["run_id"] in seen:
            raise EvaluationError("duplicate run id")
        overlap = evidence_seen.intersection(row["evidence_hashes"])
        if overlap:
            raise EvaluationError("evidence hashes must be unique across runs")
        seen.add(row["run_id"])
        evidence_seen.update(row["evidence_hashes"])
        valid.append(row)
    observed_by_route: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in valid:
        observed_by_route[row["route"]].append(row)
    routes = {route: _route_counts(observed_by_route[route], rows) for route, rows in expected_by_route.items()}
    missing = sorted(row["run_id"] for row in expected if row["run_id"] not in seen)
    if any(not expected_by_route.get(route) for route in PRIMARY_ROUTES):
        raise EvaluationError("manifest must define both primary routes")
    primary_expected = [row for route in PRIMARY_ROUTES for row in expected_by_route[route]]
    primary_rows = [row for route in PRIMARY_ROUTES for row in observed_by_route[route]]
    primary_complete = all(routes[route]["complete"] for route in PRIMARY_ROUTES)
    baseline, candidate = (observed_by_route[route] for route in PRIMARY_ROUTES)
    baseline_mean = _mean([float(row["mechanical_call_count"]) for row in baseline])
    candidate_mean = _mean([float(row["mechanical_call_count"]) for row in candidate])
    reduction = None
    if primary_complete and baseline_mean is not None and candidate_mean is not None:
        reduction = 0.0 if baseline_mean == 0 and candidate_mean == 0 else (None if baseline_mean == 0 else 1 - candidate_mean / baseline_mean)
    baseline_success = routes[PRIMARY_ROUTES[0]]["success_rate"]
    candidate_success = routes[PRIMARY_ROUTES[1]]["success_rate"]
    success_drop = baseline_success - candidate_success if primary_complete else None
    acceptance = manifest.get("acceptance", {})
    reduction_target = acceptance.get("mechanical_model_roundtrip_reduction_min", 0.5)
    success_drop_max = acceptance.get("success_rate_drop_max", 0.05)
    _finite_nonnegative(reduction_target, "acceptance.mechanical_model_roundtrip_reduction_min")
    _finite_nonnegative(success_drop_max, "acceptance.success_rate_drop_max")
    regressions = sum(len(row["protected_regressions"]) for row in primary_rows)
    efficiency_pass = primary_complete and reduction is not None and reduction >= reduction_target and success_drop is not None and success_drop <= success_drop_max + 1e-12 and regressions == 0
    return {
        "status": "available" if primary_complete else "inconclusive",
        "expected_runs": len(expected), "observed_runs": len(valid), "missing_runs": missing,
        "routes": routes,
        "primary": {
            "expected_runs": len(primary_expected), "observed_runs": len(primary_rows),
            "missing_runs": sum(routes[route]["missing"] for route in PRIMARY_ROUTES),
            "failures": sum(routes[route]["failures"] for route in PRIMARY_ROUTES),
            "timeouts": sum(routes[route]["timeouts"] for route in PRIMARY_ROUTES),
            "success_rate_baseline": baseline_success, "success_rate_candidate": candidate_success,
            "success_rate_drop": success_drop,
            "mechanical_calls_baseline_mean": baseline_mean,
            "mechanical_calls_candidate_mean": candidate_mean,
            "mechanical_roundtrip_reduction": reduction,
            "protected_regressions": regressions, "efficiency_pass": efficiency_pass,
        },
        "mechanical_roundtrip_reduction": reduction,
        "success_rate": sum(row["status"] == "success" for row in valid) / len(expected),
        "targets": {"reduction": reduction_target, "success_drop": success_drop_max, "hard_regressions": 0},
        "cost": "unknown; token usage is reported only when the run supplied it",
        "quality": {"status": "inconclusive", "reason": "preference, user review, and evidence assessment are required; scalar efficiency is insufficient", "preference_noninferiority": None, "user_review": None},
        "qualified": False,
    }


def _paired_routes(records: Sequence[Mapping[str, Any]]) -> list[tuple[tuple[Any, Any], list[Mapping[str, Any]]]]:
    groups: dict[tuple[Any, Any], list[Mapping[str, Any]]] = defaultdict(list)
    for row in records:
        if not isinstance(row, Mapping) or not isinstance(row.get("task_id"), str) or "seed" not in row or not isinstance(row.get("route"), str):
            raise EvaluationError("blinded records need task_id, seed, and route")
        groups[(row["task_id"], row["seed"])].append(row)
    paired: list[tuple[tuple[Any, Any], list[Mapping[str, Any]]]] = []
    for identity, rows in sorted(groups.items(), key=lambda item: (str(item[0][0]), repr(item[0][1]))):
        if len(rows) != 2 or len({row["route"] for row in rows}) != 2:
            raise EvaluationError("each blinded pair must contain exactly two distinct routes")
        paired.append((identity, sorted(rows, key=lambda row: row["route"])))
    return paired


def _blind_package(records: Sequence[Mapping[str, Any]], seed: int) -> tuple[list[dict[str, Any]], dict[str, dict[str, str]]]:
    rng = random.Random(seed)
    artifacts: list[dict[str, Any]] = []
    key: dict[str, dict[str, str]] = {}
    for index, ((task_id, task_seed), rows) in enumerate(_paired_routes(records), start=1):
        if rng.randrange(2):
            rows = list(reversed(rows))
        pair_id = f"blind-{index:03d}"
        artifact = {"pair_id": pair_id, "task_id": task_id, "seed": task_seed}
        for label, row in zip(("A", "B"), rows):
            # Public review artifacts deliberately carry only immutable evidence
            # identifiers.  Never copy future record fields by default: they
            # may contain a route, model label, or other unblinding metadata.
            artifact[label] = {"evidence_hashes": list(row.get("evidence_hashes", []))}
        artifacts.append(artifact)
        key[pair_id] = {label: row["route"] for label, row in zip(("A", "B"), rows)}
    rng.shuffle(artifacts)
    return artifacts, key


def blind_pairs(records: Sequence[Mapping[str, Any]], seed: int) -> list[dict[str, Any]]:
    """Return review artifacts only; route/model mapping is deliberately withheld."""
    return _blind_package(records, seed)[0]


def blind_pair_key(records: Sequence[Mapping[str, Any]], seed: int) -> dict[str, dict[str, str]]:
    """Return the private A/B-to-route key separately from blinded artifacts."""
    return _blind_package(records, seed)[1]


def task_clustered_bootstrap(records: Sequence[Mapping[str, Any]], route_a: str, route_b: str, *, seed: int, min_task_groups: int | None, samples: int = 10_000, margin: float = 0.1) -> dict[str, Any]:
    """Cluster-resample task means after retaining every seed-level score."""
    if min_task_groups is None or isinstance(min_task_groups, bool) or not isinstance(min_task_groups, int) or min_task_groups < 1:
        raise EvaluationError("min_task_groups must be explicit and positive")
    _finite_nonnegative(margin, "margin")
    if isinstance(samples, bool) or not isinstance(samples, int) or not 1 <= samples <= 10_000:
        raise EvaluationError("samples must be an integer from 1 through 10000")
    grouped: dict[str, dict[str, dict[Any, float]]] = defaultdict(lambda: defaultdict(dict))
    for row in records:
        if row.get("route") not in {route_a, route_b}:
            continue
        task_id, route, run_seed, score = row.get("task_id"), row.get("route"), row.get("seed"), row.get("preference_score")
        if not isinstance(task_id, str) or run_seed is None or isinstance(score, bool) or not isinstance(score, (int, float)) or float(score) not in _SCORES:
            raise EvaluationError("preference scores must be 0, .5, or 1 with task and seed")
        if run_seed in grouped[task_id][route]:
            raise EvaluationError("duplicate preference score for route/task/seed")
        grouped[task_id][route][run_seed] = float(score)
    task_diffs: list[float] = []
    incomplete_groups = 0
    for routes in grouped.values():
        a, b = routes.get(route_a, {}), routes.get(route_b, {})
        if not a or not b or set(a) != set(b):
            incomplete_groups += 1
            continue
        task_diffs.append(_mean(list(a.values())) - _mean(list(b.values())))
    if incomplete_groups or len(task_diffs) < min_task_groups:
        reason = "incomplete paired seed evidence" if incomplete_groups else "insufficient complete independent task groups"
        return {"status": "inconclusive", "reason": reason, "task_groups": len(task_diffs), "incomplete_task_groups": incomplete_groups, "required_task_groups": min_task_groups, "mean": None, "interval": None, "margin": margin}
    rng = random.Random(seed)
    means = [_mean([task_diffs[rng.randrange(len(task_diffs))] for _ in task_diffs]) for _ in range(samples)]
    means.sort()
    lo = means[int(0.025 * samples)]
    hi = means[max(0, math.ceil(0.975 * samples) - 1)]
    return {"status": "available", "task_groups": len(task_diffs), "incomplete_task_groups": 0, "required_task_groups": min_task_groups, "mean": _mean(task_diffs), "interval": [lo, hi], "margin": margin, "samples": samples, "noninferior": lo >= -margin}
