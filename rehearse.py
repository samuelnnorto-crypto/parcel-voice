"""Generate 4 artificial caller clips. Run recognition, local routing, the tool and speech."""

import argparse
import json
import logging
import time
from pathlib import Path

from engine import Desk, LocalChat, SampleCarrier
from speech import Speech

SCRIPTS = [
    "Could you check order four eight two one?",
    "When will it arrive?",
    "What about order seven three one six?",
    "Can you try again?",
]


def rehearse(assets, out, port):
    desk = Desk(LocalChat(port), SampleCarrier(fail_first=["7316"]))
    speech = Speech(assets)
    records = []
    out.mkdir(parents=True, exist_ok=True)
    for i, prompt in enumerate(SCRIPTS):
        a = speech.speak(prompt, "am_michael", 0.97)
        (out / f"ask-{i + 1}.wav").write_bytes(a)
        started = time.monotonic()
        text = speech.hear(a)
        decoded = time.monotonic()
        record = desk.run(text).record()
        answered = time.monotonic()
        print("Turn", i + 1, record, flush=True)
        b = speech.speak(record["reply"], "af_heart", 1.01)
        end = time.monotonic()
        (out / f"reply-{i + 1}.wav").write_bytes(b)
        record["script"] = prompt
        record["timing_ms"] = {
            k: round(v * 1000)
            for k, v in [
                ("stt", decoded - started),
                ("agent", answered - decoded),
                ("tts", end - answered),
            ]
        }
        records.append(record)
        (out / "trace.json").write_text(
            json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    assert [(r["intent"], r["order_id"], r["outcome"]) for r in records] == [
        ("status", "4821", "ok"),
        ("eta", "4821", "ok"),
        ("status", "7316", "timeout"),
        ("retry", "7316", "ok"),
    ]
    assert records[1]["eta"] == "Friday, 2–4 PM"
    assert records[2]["status"] is None and records[2]["eta"] is None
    assert records[3]["status"] == "Ready for pickup" and records[3]["eta"] is None
    assert desk.tool.calls == ["4821", "4821", "7316", "7316"]
    print("All four turns verified.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("recording"))
    ap.add_argument("--port", type=int, default=18746)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    rehearse(args.assets, args.out, args.port)
