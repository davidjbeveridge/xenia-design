#!/usr/bin/env python3
"""Capture, validate, render, and optionally submit sanitized Xenia reflections.

The default operation is local. GitHub submission is opt-in and only uses the
repository persisted by ``configure``; no transcript or inferred repository is
ever sent.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import math
import fcntl
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable

VERSION = 1
DEFAULT_CONFIG = Path.home() / ".xenia" / "session-feedback.json"
DEFAULT_OUTBOX = Path.home() / ".xenia" / "session-feedback-outbox"
TOP_KEYS = {"version", "session_key", "summary", "outcome", "corrections", "operations", "model_usage", "next_experiment"}
CORRECTION_KEYS = {"category", "observation", "improvement", "evidence"}
FORBIDDEN = re.compile(
    r"(?ix)(?:-----BEGIN [^-]+-----|(?:api[_ -]?key|secret|token|password|passwd|authorization|bearer)\s*[:=]|\b[A-Za-z0-9_./+-]{20,}\.(?:json|pem|key)\b|(?:/Users/|/home/|[A-Z]:\\)|\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,})"
)
MARKER_PREFIX = "xenia-session-feedback"
MAX_TEXT = 4000
MAX_MAP = 32
REPO_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*")
SENSITIVE = re.compile(r"(?:gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]+|sk-[A-Za-z0-9_-]{16,}|AKIA[A-Z0-9]{16}|(?:/tmp/|/var/|file://)|(?<!\w)@[A-Za-z0-9_-]+)")


class FeedbackError(ValueError):
    pass


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise FeedbackError(f"cannot read JSON {path}: {exc}") from exc


def _write(value: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, ensure_ascii=False, sort_keys=True)
            stream.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _text(value: Any, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise FeedbackError(f"{field} must be a non-empty string")
    if len(value) > MAX_TEXT:
        raise FeedbackError(f"{field} exceeds {MAX_TEXT} characters")
    if FORBIDDEN.search(value) or SENSITIVE.search(value):
        raise FeedbackError(f"{field} contains secret-like, private-path, or identity text")


def validate_feedback(feedback: Any) -> dict[str, list[str]]:
    errors: list[str] = []
    if not isinstance(feedback, dict):
        return {"errors": ["feedback must be an object"], "warnings": []}
    extra = set(feedback) - TOP_KEYS
    missing = TOP_KEYS - set(feedback)
    if extra:
        errors.append("unknown fields: " + ", ".join(sorted(extra)))
    if missing:
        errors.append("missing fields: " + ", ".join(sorted(missing)))
    if type(feedback.get("version")) is not int or feedback.get("version") != VERSION:
        errors.append("version must be 1")
    try:
        _text(feedback.get("session_key"), "session_key")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", feedback["session_key"]):
            errors.append("session_key must be an opaque identifier")
        for field in ("summary", "outcome", "next_experiment"):
            _text(feedback.get(field), field)
        corrections = feedback.get("corrections")
        if not isinstance(corrections, list) or len(corrections) > 32:
            errors.append("corrections must be an array with at most 32 items")
        else:
            for i, item in enumerate(corrections):
                if not isinstance(item, dict):
                    errors.append(f"corrections[{i}] must be an object"); continue
                if set(item) != CORRECTION_KEYS:
                    errors.append(f"corrections[{i}] fields must be category, observation, improvement, evidence")
                for key in CORRECTION_KEYS:
                    try: _text(item.get(key), f"corrections[{i}].{key}")
                    except FeedbackError as exc: errors.append(str(exc))
        for field in ("operations", "model_usage"):
            value = feedback.get(field)
            if not isinstance(value, dict) or len(value) > MAX_MAP or any(not isinstance(k, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,63}", k) or not isinstance(v, (str, int, float, bool)) or (isinstance(v, float) and not math.isfinite(v)) for k, v in value.items()):
                errors.append(f"{field} must be an object of scalar observations")
            else:
                for key, value_item in value.items():
                    if key.lower() in {'password', 'secret', 'token', 'authorization', 'api_key'} or FORBIDDEN.search(key) or SENSITIVE.search(key) or (isinstance(value_item, str) and (FORBIDDEN.search(value_item) or SENSITIVE.search(value_item) or len(value_item) > MAX_TEXT)) or (isinstance(value_item, int) and not isinstance(value_item, bool) and abs(value_item) > 10**15):
                        errors.append(f"{field} contains invalid or sensitive content")
    except (KeyError, FeedbackError) as exc:
        errors.append(str(exc))
    return {"errors": errors, "warnings": []}


def fingerprint(feedback: dict[str, Any], repository: str = "") -> str:
    encoded = json.dumps({"version": feedback.get("version"), "session_key": feedback.get("session_key"), "repository": repository}, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(encoded).hexdigest()[:24]


def marker(feedback: dict[str, Any], repository: str = "") -> str:
    return f"<!-- {MARKER_PREFIX}:{fingerprint(feedback, repository)} -->"


def render_issue(feedback: dict[str, Any], repository: str = "") -> tuple[str, str]:
    result = validate_feedback(feedback)
    if result["errors"]:
        raise FeedbackError("invalid feedback: " + "; ".join(result["errors"]))
    title = f"Xenia session reflection: {feedback['outcome'][:80]}"
    lines = [marker(feedback, repository), "## Session reflection", "", f"**Summary:** {feedback['summary']}", f"**Outcome:** {feedback['outcome']}", "", "### Corrections"]
    for item in feedback["corrections"]:
        lines += [f"- **{item['category']}** — {item['observation']}", f"  - Improvement: {item['improvement']}", f"  - Evidence: {item['evidence']}"]
    lines += ["", "### Operations", "", "```json", json.dumps(feedback["operations"], sort_keys=True), "```", "", "### Model usage", "", "```json", json.dumps(feedback["model_usage"], sort_keys=True), "```", "", f"### Next experiment\n\n{feedback['next_experiment']}" ]
    return title, "\n".join(lines) + "\n"


def load_config(path: Path = DEFAULT_CONFIG) -> dict[str, Any]:
    config = _json(path)
    validate_config(config)
    return config


def validate_config(config: Any, allow_local: bool = False) -> None:
    if not isinstance(config, dict) or set(config) != {"version", "repository", "outbox", "auto_submit", "authorized"} or type(config["version"]) is not int or config["version"] != VERSION:
        raise FeedbackError("malformed configuration")
    repo = config["repository"]
    if not isinstance(repo, str) or not (REPO_RE.fullmatch(repo) or (allow_local and repo == "" and not config["authorized"] and not config["auto_submit"])):
        raise FeedbackError("configuration repository must be owner/name")
    if not isinstance(config["outbox"], str) or not config["outbox"] or not isinstance(config["auto_submit"], bool) or not isinstance(config["authorized"], bool):
        raise FeedbackError("malformed configuration")
    if config["auto_submit"] and not config["authorized"]:
        raise FeedbackError("auto-submit requires explicit host authorization")


def configure(path: Path, repo: str, outbox: Path, auto_submit: bool, authorized: bool) -> dict[str, Any]:
    if not REPO_RE.fullmatch(repo):
        raise FeedbackError("repository must be owner/name")
    if auto_submit and not authorized:
        raise FeedbackError("auto-submit requires explicit host authorization")
    result = {"version": VERSION, "repository": repo, "outbox": str(outbox.expanduser()), "auto_submit": auto_submit, "authorized": authorized}
    _write(result, path); return result


@contextmanager
def _lock(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / '.lock').open('a') as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise FeedbackError('outbox is busy; retry later') from exc
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def _existing(outbox: Path, name: str) -> Path | None:
    for state in ('sent', 'failed', 'pending'):
        candidate = outbox / state / name
        if candidate.exists():
            return candidate
    return None


def enqueue(feedback: dict[str, Any], outbox: Path, repository: str = "") -> Path:
    title, body = render_issue(feedback, repository)
    record = {"feedback": feedback, "title": title, "body": body, "fingerprint": fingerprint(feedback, repository), "status": "pending", "created_at": int(time.time()), "repository": repository}
    outbox = outbox.expanduser(); outbox.mkdir(parents=True, exist_ok=True)
    pending = outbox / "pending"; pending.mkdir(exist_ok=True)
    with _lock(outbox):
        path = pending / f"{record['fingerprint']}.json"
        existing = _existing(outbox, path.name)
        if existing:
            old = _json(existing)
            if old.get('feedback') != feedback:
                revision = hashlib.sha256(json.dumps(feedback, sort_keys=True).encode()).hexdigest()[:24]
                _write(feedback, outbox/'revisions'/record['fingerprint']/(revision + '.json'))
            if old.get('status') not in {'sent', 'uncertain'}:
                record['created_at'] = old['created_at']
                _write(record, existing)
            return existing
        _write(record, path)
        return path


def _gh(args: list[str], timeout: float = 15.0, runner: Callable[..., Any] = subprocess.run) -> Any:
    return runner(["gh", *args], capture_output=True, text=True, timeout=timeout, check=False)


def _lookup(repo: str, mark: str, runner: Callable[..., Any]) -> str | None:
    try:
        result = _gh(['api', '--paginate', '--slurp', f'repos/{repo}/issues?state=all&per_page=100'], runner=runner)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise FeedbackError('GitHub lookup unavailable') from exc
    if result.returncode:
        raise FeedbackError('GitHub lookup failed; check gh authentication or network')
    try:
        pages = json.loads(result.stdout)
    except (ValueError, TypeError) as exc:
        raise FeedbackError('GitHub lookup returned malformed JSON') from exc
    if not isinstance(pages, list) or any(not isinstance(page, list) for page in pages):
        raise FeedbackError('GitHub lookup returned malformed pages')
    for page in pages:
        for item in page:
            if not isinstance(item, dict) or not isinstance(item.get('body'), (str, type(None))):
                raise FeedbackError('GitHub lookup returned malformed issue')
            if mark in (item.get('body') or '') and not item.get('pull_request'):
                url = item.get('html_url', '')
                if not isinstance(url, str) or not re.fullmatch(re.escape(f'https://github.com/{repo}/issues/') + r'[1-9][0-9]*', url):
                    raise FeedbackError('GitHub receipt destination mismatch')
                return url
    return None


def submit_record(record_path: Path, config: dict[str, Any], runner: Callable[..., Any] = subprocess.run) -> str:
    """Attempt under the outbox lock. Persist uncertainty BEFORE remote mutation."""
    validate_config(config)
    if not config.get('authorized'):
        raise FeedbackError('GitHub submission is not authorized')
    record = _json(record_path); feedback = record['feedback']; repo = config['repository']
    if record.get('repository') != repo or record.get('fingerprint') != fingerprint(feedback, repo):
        raise FeedbackError('outbox destination or fingerprint mismatch')
    title, body = render_issue(feedback, repo); mark = marker(feedback, repo)
    existing = _lookup(repo, mark, runner)
    if existing:
        return 'duplicate:' + existing
    if record.get('status') == 'uncertain':
        raise FeedbackError('GitHub create uncertain; no marker visible. Reconcile manually before another create.')
    record.update(status='uncertain', attempted_at=int(time.time()))
    _write(record, record_path)
    try:
        created = _gh(['issue', 'create', '--repo', repo, '--title', title, '--body', body], runner=runner)
    except (OSError, subprocess.TimeoutExpired):
        created = None
    if created is not None and created.returncode == 0:
        url = created.stdout.strip()
        if re.fullmatch(re.escape(f'https://github.com/{repo}/issues/') + r'[1-9][0-9]*', url):
            return 'created:' + url
    existing = _lookup(repo, mark, runner)
    if existing:
        return 'reconciled:' + existing
    raise FeedbackError('GitHub create uncertain; preserved for reconciliation without automatic recreation')


def finalize(feedback: dict[str, Any], config: dict[str, Any], submit: bool = False, runner: Callable[..., Any] = subprocess.run) -> str:
    validate_config(config, allow_local=True)
    path = enqueue(feedback, Path(config["outbox"]), config.get("repository", ""))
    if not submit and not config.get("auto_submit"): return f"pending:{path}"
    return submit_pending(path, config, runner)


def submit_pending(path: Path, config: dict[str, Any], runner: Callable[..., Any] = subprocess.run) -> str:
    validate_config(config)
    outbox = Path(config['outbox']).expanduser()
    with _lock(outbox):
        existing = _existing(outbox, path.name)
        if existing is None:
            raise FeedbackError('outbox record missing')
        path = existing
        record = _json(path)
        if record.get('repository') != config['repository']:
            raise FeedbackError('outbox destination mismatch')
        if record.get('status') == 'sent':
            return record['result']
        try:
            result = submit_record(path, config, runner)
        except FeedbackError as exc:
            record = _json(path)
            record.update(status='uncertain' if record.get('status') == 'uncertain' else 'failed', failure=str(exc), failed_at=int(time.time()))
            target = outbox/'failed'/path.name
            _write(record, target)
            if path != target:
                path.unlink()
            return 'failed:' + str(exc)
        record = _json(path)
        record.update(status='sent', result=result, url=result.split(':', 1)[1], submitted_at=int(time.time()))
        record.pop('failure', None)
        target = outbox/'sent'/path.name
        _write(record, target)
        if path != target:
            path.unlink()
        return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__); sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("configure"); c.add_argument("--config", type=Path, default=DEFAULT_CONFIG); c.add_argument("--repo", required=True); c.add_argument("--outbox", type=Path, default=DEFAULT_OUTBOX); c.add_argument("--auto-submit", action="store_true"); c.add_argument("--authorized", action="store_true")
    init = sub.add_parser("init"); init.add_argument("--session-key", required=True); init.add_argument("--summary", required=True); init.add_argument("--outcome", required=True); init.add_argument("--next-experiment", required=True); init.add_argument("--out", type=Path)
    for name in ("validate", "render", "finalize", "submit"):
        p = sub.add_parser(name); p.add_argument("feedback", type=Path); p.add_argument("--config", type=Path, default=DEFAULT_CONFIG); p.add_argument("--submit", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "configure": print(json.dumps(configure(args.config, args.repo, args.outbox, args.auto_submit, args.authorized), indent=2)); return 0
        if args.command == "init":
            feedback = {"version": VERSION, "session_key": args.session_key, "summary": args.summary, "outcome": args.outcome, "corrections": [], "operations": {}, "model_usage": {}, "next_experiment": args.next_experiment}
            result = validate_feedback(feedback)
            if result["errors"]: raise FeedbackError("invalid feedback: " + "; ".join(result["errors"]))
            if args.out: _write(feedback, args.out)
            else: print(json.dumps(feedback, indent=2))
            return 0
        feedback = _json(args.feedback); result = validate_feedback(feedback)
        if args.command == "validate": print(json.dumps(result, indent=2)); return 1 if result["errors"] else 0
        if args.command == "render": title, body = render_issue(feedback); print(title + "\n\n" + body); return 0
        if not args.config.exists() and args.config != DEFAULT_CONFIG:
            raise FeedbackError('explicit configuration file does not exist')
        config = load_config(args.config) if args.config.exists() else {'version': VERSION, 'repository': '', 'outbox': str(DEFAULT_OUTBOX), 'auto_submit': False, 'authorized': False}
        if args.command == "submit":
            result = submit_pending(enqueue(feedback, Path(config["outbox"]), config["repository"]), config); print(result); return 1 if result.startswith("failed:") else 0
        result = finalize(feedback, config, args.submit); print(result); return 1 if result.startswith("failed:") else 0
    except (FeedbackError, OSError, KeyError) as exc:
        print(f"session-feedback: {exc}", file=sys.stderr); return 2


if __name__ == "__main__": raise SystemExit(main())
