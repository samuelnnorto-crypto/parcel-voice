"""Extra paraphrases kept separate from prompt edits. No training or accuracy claims."""

import argparse
import json

import compare as c
from engine import LocalChat

VALIDATION = [
    ("Please locate shipment 4821 for me.", None, None, "status"),
    ("Has my parcel shipped yet?", "4821", "status", "status"),
    ("Could I get an update on 7316?", "4821", "eta", "status"),
    ("Which day should I stay home to sign for it?", "4821", "status", "eta"),
    ("Is there an estimated arrival time?", "4821", "status", "eta"),
    ("Will it get here by tomorrow?", "4821", "status", "eta"),
    ("Give it another shot.", "7316", "status", "retry"),
    ("Would you mind trying that again?", "7316", "status", "retry"),
    ("Retry the last request, please.", "7316", "eta", "retry"),
    ("Is your store open on weekends?", None, None, "other"),
    ("Please cancel this purchase.", "7316", "status", "other"),
    ("Can I speak with someone about a missing receipt?", "4821", "eta", "other"),
]
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--port", type=int, default=18746)
    args = ap.parse_args()
    rows = c.compare(LocalChat(args.port), VALIDATION)
    if args.out:
        with open(args.out, "w", encoding="utf8") as f:
            json.dump(rows, f, indent=2)
