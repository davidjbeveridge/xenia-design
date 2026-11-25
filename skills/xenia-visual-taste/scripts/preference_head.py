#!/usr/bin/env python3
"""Train a small, order-invariant UI ranker from locally cached frozen embeddings."""
import argparse
import json
import math
from pathlib import Path


def vector(v):
    if not v or not all(type(x) in (float, int) and math.isfinite(x) for x in v):
        raise ValueError("Expected a nonempty finite vector")
    norm = math.hypot(*v)
    if not norm:
        raise ValueError("Zero embedding")
    return [x / norm for x in v]


def difference(a, b):
    a, b = vector(a), vector(b)
    if len(a) != len(b):
        raise ValueError("Embedding dimensions differ")
    return [i - j for i, j in zip(a, b)]


def dot(a, b):
    if len(a) != len(b):
        raise ValueError("Embedding dimension differs from trained head")
    return sum(i * j for i, j in zip(a, b))


def fit(rows, encoder, product_class):
    train = []
    groups, images, ids = {}, {}, set()
    for row in rows:
        if row["encoder"] != encoder or row["product_class"] != product_class:
            raise ValueError("Use one encoder revision and product class per run")
        split, group = row["split"], row["group"]
        if split not in ("train", "calibration", "test") or not group or row["pair_id"] in ids:
            raise ValueError("Expected unique pairs with declared family and split")
        ids.add(row["pair_id"])
        if groups.setdefault(group, split) != split:
            raise ValueError("Workflow family leaks between splits")
        for sha in (row["sha256_a"], row["sha256_b"]):
            if len(sha) != 64 or set(sha) - set("0123456789abcdef"):
                raise ValueError("Expected lowercase image SHA-256")
            if images.setdefault(sha, split) != split:
                raise ValueError("Image leaks between splits")
        if row["winner"] not in ("a", "b", "tie", "abstain"):
            raise ValueError("Unknown label")
        if split == "train" and row["winner"] in ("a", "b"):
            if row["label_origin"] != "human" or row["source_rights"] not in ("owned", "licensed-commercial"):
                raise ValueError("Fit only human decisions on cleared example images")
            y = 1 if row["winner"] == "a" else -1
            train.append((difference(row["a"], row["b"]), y))
    if len(train) < 2:
        raise ValueError("Need at least two decisive training pairs")
    weights = [0.] * len(train[0][0])
    for _ in range(120):
        grad = [0.01 * w for w in weights]
        for x, y in train:
            margin = max(-30, min(30, y * dot(weights, x)))
            step = -y / (1 + math.exp(margin)) / len(train)
            grad = [g + step * i for g, i in zip(grad, x)]
        weights = [w - 0.5 * g for w, g in zip(weights, grad)]
    return {"schema": "xenia-frozen-ranker-v1", "encoder": encoder, "product_class": product_class,
            "weights": weights, "training_pairs": len(train)}


def predict(head, row, threshold):
    if not 0 <= threshold or not math.isfinite(threshold):
        raise ValueError("Invalid abstention margin")
    if head["schema"] != "xenia-frozen-ranker-v1" or any(head[k] != row[k] for k in ("encoder", "product_class")):
        raise ValueError("Encoder or product class mismatch")
    margin = dot(head["weights"], difference(row["a"], row["b"]))
    return {"pair_id": row["pair_id"], "winner": "abstain" if abs(margin) <= threshold else "a" if margin > 0 else "b",
            "margin": margin, "ship_a": "unknown", "ship_b": "unknown"}


def rows(path):
    with Path(path).open() as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("pairs")
    t.add_argument("--encoder", required=True)
    t.add_argument("--product-class", required=True)
    v = sub.add_parser("predict")
    v.add_argument("head", type=Path)
    v.add_argument("pairs")
    v.add_argument("--margin", type=float, required=True)
    a = p.parse_args()
    try:
        if a.cmd == "train":
            print(json.dumps(fit(rows(a.pairs), a.encoder, a.product_class)))
        else:
            head = json.loads(a.head.read_text())
            for row in rows(a.pairs):
                print(json.dumps(predict(head, row, a.margin)))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        p.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
