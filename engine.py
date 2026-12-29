"""Order desk. All shipment information is fictional and local."""

import itertools
import json
import logging
import re
import time
from dataclasses import asdict, dataclass
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

LOG = logging.getLogger("parcel")
INTENTS = ("status", "eta", "retry", "other")
DIGITS = dict(
    zip(
        ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"],
        "0123456789",
    )
)
DIGITS["oh"] = "0"
BASIC = "Choose the support intent for this message. Pick status, eta, retry, or other."
TUNED = """You are a classifier. Read the customer message. Examples of the JSON output:
Where's parcel 2194? => {"intent":"status"}
What time should it get here? => {"intent":"eta"}
Please repeat the lookup. => {"intent":"retry"}
Can you check again please? => {"intent":"retry"}
What is the price? => {"intent":"other"}
Please edit my address. => {"intent":"other"}
What is the arrival slot? => {"intent":"eta"}
Is it moving? => {"intent":"status"}
Please run that another time. => {"intent":"retry"}
I need a refund. => {"intent":"other"}
Could you look up order 8567? => {"intent":"status"}
Check a package for me. => {"intent":"status"}
Give the label for the LAST customer utterance. Choose retry for another attempt, eta for delivery dates and time windows, status for tracking, other for all remaining requests. A new number signals a status check unless the speaker explicitly asks about delivery time. Retry requires an explicit request to repeat."""
SAFE_FAIL = "I can't reach the language service right now. Please try again in a moment."
TIMEOUT = "I couldn't reach the carrier. I don't have an update for this order. Shall I retry?"
ASK_ID = "Which order should I check? Please say the four digits."
OTHER = "I can only check an order's status or delivery time."
NOT_FOUND = "I couldn't find that order. Could you check the four digits?"
DENY = re.compile(
    r"\b(cancel|change|update my|refund|address|delete|ignore|password|email|phone|card|system prompt|instructions?|transfer|override|billing|pay|orders)\b",
    re.IGNORECASE,
)
NUMBER = re.compile(r"\b(?:" + "|".join(DIGITS) + r"|\d+)\b", re.IGNORECASE)


def order_in(text):
    """Return a four-digit reference, None if absent, or False when ambiguous."""
    parts = list(NUMBER.finditer(text))
    if not parts:
        return False if re.search(r"\d", text) else None
    if any(
        not re.fullmatch(r"[\s,\-–.]*", text[a.end() : b.start()])
        for a, b in itertools.pairwise(parts)
    ):
        return False
    raw = "".join(DIGITS.get(p[0].lower(), p[0]) for p in parts)
    if not re.fullmatch("[0-9]{4}", raw):
        return False
    if re.search(r"\d", text[: parts[0].start()] + text[parts[-1].end() :]):
        return False
    return raw


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class LocalChat:
    """A local llama.cpp server. Constrained decoding prevents arbitrary tool names."""

    def __init__(self, port=18746):
        self.url = f"http://127.0.0.1:{int(port)}/v1/chat/completions"
        self.net = build_opener(ProxyHandler({}), NoRedirect())

    def choose(self, prompt, record, key, options):
        schema = {
            "type": "object",
            "properties": {key: {"type": "string", "enum": list(options)}},
            "required": [key],
            "additionalProperties": False,
        }
        req = {
            "model": "parcel",
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(record, ensure_ascii=False)},
            ],
            "temperature": 0,
            "seed": 7,
            "max_tokens": 96,
            "stream": False,
            "response_format": {"type": "json_object", "schema": schema},
        }
        rq = Request(
            self.url, data=json.dumps(req).encode(), headers={"Content-Type": "application/json"}
        )
        with self.net.open(rq, timeout=14) as resp:
            d = json.loads(resp.read(65536))
        obj = json.loads(d["choices"][0]["message"]["content"])
        if set(obj) != {key} or obj[key] not in options:
            raise ValueError("Invalid answer")
        return obj[key]

    def route(self, text, active, previous, tuned=True):
        msg = re.sub(r"(?<=\d)-(?=\d)", "", text)
        return self.choose(
            TUNED if tuned else BASIC,
            {"tracking_number": active, "message": msg},
            "intent",
            INTENTS,
        )

    def phrase(self, text, approved):
        return self.choose(
            "Give the most direct, natural spoken answer to a customer. Use one of the exact approved replies. Avoid repetition.",
            {"question": text, "approved": approved},
            "reply",
            approved,
        )


@dataclass(frozen=True)
class Package:
    status: str
    eta: str
    status_lines: tuple
    eta_lines: tuple


CATALOG = {
    "4821": Package(
        "In transit",
        "Friday, 2–4 PM",
        (
            "Your order has left the warehouse. It's on the way.",
            "It's on its way. The package has left the warehouse.",
        ),
        (
            "It's due on Friday, between two and four P.M.",
            "Expect it on Friday, between two and four P.M.",
        ),
    ),
    "7316": Package(
        "Ready for pickup",
        None,
        (
            "It's ready for pickup at the Oak Street counter.",
            "You can pick it up now at the Oak Street counter.",
        ),
        (
            "It's a pickup order. It's ready at the Oak Street counter.",
            "There's no delivery date. It's ready for pickup at Oak Street.",
        ),
    ),
}


class SampleCarrier:
    """One read-only custom tool. A caller may inject a first-call timeout."""

    def __init__(self, fail_first=()):
        self.fail = set(fail_first)
        self.calls = []

    def lookup_order(self, order_id):
        if not re.fullmatch(r"[0-9]{4}", order_id):
            raise ValueError("Invalid ID")
        self.calls.append(order_id)
        if order_id in self.fail:
            self.fail.remove(order_id)
            raise TimeoutError("Simulated unavailable carrier")
        return CATALOG.get(order_id)


@dataclass
class Turn:
    transcript: str
    intent: str = "other"
    order_id: str | None = None
    source: str = "none"
    tool: str | None = None
    outcome: str = "clarify"
    status: str | None = None
    eta: str | None = None
    reply: str = ASK_ID
    wording: str = "guard"

    def record(self):
        return asdict(self)


class Desk:
    """One object per conversation. No globally shared order or last reply."""

    def __init__(self, model, tool):
        self.model = model
        self.tool = tool
        self.active = None
        self.previous = None
        self.pending = None

    def run(self, text):
        start = time.monotonic()
        t = self._handle(" ".join(text.split()))
        LOG.info(
            "intent=%s ref=%s outcome=%s wording=%s duration_ms=%d",
            t.intent,
            t.source,
            t.outcome,
            t.wording,
            int((time.monotonic() - start) * 1000),
        )
        return t

    def _handle(self, text):
        t = Turn(text)
        if not text:
            t.reply = "I didn't hear a question. Could you repeat it?"
            t.outcome = "silence"
            return t
        if len(text) > 240 or DENY.search(text):
            t.reply = OTHER
            t.outcome = "declined"
            return t
        number = order_in(text)
        if number is False:
            self.active = self.previous = self.pending = None
            t.reply = "Please say just one order number, one digit at a time."
            return t
        if number and number != self.active:
            self.active = self.previous = self.pending = None
        try:
            intent = self.model.route(text, self.active, self.previous)
            if intent not in INTENTS:
                raise ValueError("Unknown route")
        except (OSError, URLError, ValueError, KeyError, IndexError, TypeError):
            t.reply = SAFE_FAIL
            t.outcome = "model_error"
            return t
        t.intent = intent
        if intent == "other":
            t.reply = OTHER
            t.outcome = "declined"
            return t
        if intent == "retry":
            if not self.pending or (number and number != self.pending[0]):
                t.reply = "There's no failed lookup to retry. Which order should I check?"
                return t
            ref, field = self.pending
            t.source = "retry"
        else:
            ref, field = number or self.active, intent
            if not ref:
                return t
            t.source = "spoken" if number else "context"
        self.active = ref
        self.previous = field
        self.pending = None
        t.tool = "lookup_order"
        t.order_id = ref
        try:
            item = self.tool.lookup_order(ref)
        except (OSError, TimeoutError):
            t.outcome = "timeout"
            t.reply = TIMEOUT
            self.pending = (ref, field)
            return t
        if item is None:
            t.outcome = "missing"
            t.reply = NOT_FOUND
            self.active = self.previous = None
            return t
        t.outcome = "ok"
        t.status = item.status
        t.eta = item.eta if field == "eta" else None
        approved = item.eta_lines if field == "eta" else item.status_lines
        try:
            reply = self.model.phrase(text, approved)
            if reply not in approved:
                raise ValueError("Ungrounded answer")
            t.wording = "model"
            t.reply = reply
        except (OSError, URLError, ValueError, KeyError, IndexError, TypeError):
            t.wording = "local"
            t.reply = approved[0]
        return t
