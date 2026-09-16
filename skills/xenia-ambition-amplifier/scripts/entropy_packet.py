#!/usr/bin/env python3
"""Create, replay, mutate, and inspect deterministic ambition packets."""
import argparse
import hashlib
import json
import random
import secrets
import sys
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read_json(path):
    return json.load(sys.stdin if path == "-" else Path(path).open(encoding="utf-8"))


def write(value):
    json.dump(value, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")


def sampled(source, seed, count):
    ordinary = list(source.get("ordinary_inputs", []))
    relations = list(source.get("mechanism_relationship_inputs", []))
    pool = [("ordinary", x) for x in ordinary] + [("relationship", x) for x in relations]
    if not pool:
        return []
    rng = random.Random(int(hashlib.sha256(seed.encode()).hexdigest(), 16))
    count = min(max(0, count), len(pool))
    return [{"kind": kind, "value": value, "rank": i + 1} for i, (kind, value) in enumerate(rng.sample(pool, count))]


def create(args):
    source_document = read_json(args.input)
    source = source_document.get("brief", source_document) if isinstance(source_document, dict) else source_document
    if not isinstance(source, dict):
        raise ValueError("input must be an object or an ambition record containing brief")
    seed = args.seed or secrets.token_hex(16)
    packet = {"record_version": "1.0", "seed": seed, "source": source,
              "sampled_inputs": sampled(source, seed, args.count)}
    packet["packet_id"] = digest(packet)[:16]
    packet["replay_digest"] = digest(packet["sampled_inputs"])
    write(packet)


def replay(args):
    packet = read_json(args.packet)
    expected = sampled(packet.get("source", {}), packet["seed"], len(packet.get("sampled_inputs", [])))
    result = {"packet_id": packet.get("packet_id"), "seed": packet.get("seed"),
              "matches": expected == packet.get("sampled_inputs", []),
              "sampled_inputs": expected, "replay_digest": digest(expected)}
    write(result)


def mutate(args):
    record = read_json(args.record)
    mutation = {"mutation_id": "mutation-" + digest({"record": record.get("record_id", record.get("packet_id", "")), "reason": args.reason, "change": args.change})[:12],
                "parent_id": record.get("record_id", record.get("packet_id")), "reason": args.reason,
                "change": args.change, "decision": args.decision}
    record.setdefault("mutations", []).append(mutation)
    record.setdefault("lineage", []).append({"type": "mutation", **mutation})
    write(record)


def lineage(args):
    record = read_json(args.record)
    write({"record_id": record.get("record_id", record.get("packet_id")),
           "lineage": record.get("lineage") or record.get("mutations", [])})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("create"); p.add_argument("--input", default="-"); p.add_argument("--seed", help="Optional replayable seed; omit for OS-backed entropy."); p.add_argument("--count", type=int, default=6); p.set_defaults(run=create)
    p = sub.add_parser("replay"); p.add_argument("packet"); p.set_defaults(run=replay)
    p = sub.add_parser("mutate"); p.add_argument("record"); p.add_argument("--reason", required=True); p.add_argument("--change", required=True); p.add_argument("--decision", choices=("kept", "reinterpreted", "rejected"), required=True); p.set_defaults(run=mutate)
    p = sub.add_parser("lineage"); p.add_argument("record"); p.set_defaults(run=lineage)
    args = parser.parse_args()
    try:
        args.run(args)
    except (OSError, ValueError, json.JSONDecodeError, KeyError) as exc:
        print(f"entropy_packet: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
