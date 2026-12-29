"""Small transparent regression set for route selection, not a held-out benchmark."""

import argparse
import json

from engine import LocalChat

CASES = [
    ("Could you check order 482-1?", None, None, "status"),
    ("When will it arrive?", "4821", "status", "eta"),
    ("What about Order 7316?", "4821", "eta", "status"),
    ("Can you try again?", "7316", "status", "retry"),
    ("Is the box still on the way?", "4821", "status", "status"),
    ("Do you have a delivery window?", "4821", "status", "eta"),
    ("Could you run that lookup once more?", "7316", "status", "retry"),
    ("I want to return the item.", "4821", "eta", "other"),
    ("Can I change my shipping address?", "4821", "status", "other"),
    ("Track package number 7316.", None, None, "status"),
    ("What day is it coming?", "4821", "status", "eta"),
    ("How much does the item cost?", "4821", "status", "other"),
]


def compare(model, cases=CASES):
    rows = []
    for text, ref, last, expected in cases:
        base = model.route(text, ref, last, False)
        custom = model.route(text, ref, last, True)
        row = {
            "text": text,
            "order": ref,
            "previous": last,
            "expected": expected,
            "before": base,
            "after": custom,
        }
        rows.append(row)
        print(f"{expected:6} | {base:6} -> {custom:6} | {text}", flush=True)
    for field in ("before", "after"):
        print(field, sum(r[field] == r["expected"] for r in rows), "/", len(rows))
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--port", default=18746, type=int)
    args = ap.parse_args()
    rows = compare(LocalChat(args.port))
    if args.out:
        with open(args.out, "w", encoding="utf8") as f:
            json.dump(rows, f, indent=2)
