"""The model layer of the search bar: Claude on Amazon Bedrock picks the calculation.

It is asked only when the rules in search.py cannot read a prompt. It returns
one of the same four calls ({tool, args}) or nothing. The engine then works
out the answer, so no number on the page is written by the model.

What is sent to Bedrock: the typed prompt, the flavour names and the first and
last date of the sales data. No sales figures, stock, recipes or file contents.

Settings (see config.py):
  LICKLES_ASK_MODEL   "off" turns this layer off. Anything else leaves it on.
  LICKLES_ASK_ROUTE   "runtime" (default) or "mantle", the Bedrock endpoint.
  LICKLES_ASK_MODEL_ID  the model id, if the default for the route is not wanted.
  AWS_REGION          defaults to ap-south-1.
"""
from __future__ import annotations

import os
import time
from datetime import date

import config
from store import Store

REGION = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "ap-south-1"
MODEL_IDS = {"mantle": "anthropic.claude-haiku-5-5", "runtime": "global.anthropic.claude-haiku-5-5"}
COOLDOWN = 300          # seconds to leave Bedrock alone after it fails
STATUS = {"state": "not tried", "detail": "", "at": 0.0}

SYSTEM = """You route questions typed into the search bar of an operations app for a snack brand. \
The people typing are the brand's own operations team. They write short prompts, often in Indian \
English, with numbers like "50k", "2.5 lakh" (250,000) or "1,74,096" (174,096).

The app can run four calculations, one per tool. Your whole job is to pick the one calculation that \
answers the prompt and fill in its inputs from what the person typed. The app then runs it and shows \
its own table. You never work out or state a number yourself, and you do not write an answer.

Simple keyword rules have already tried this prompt and could not read it, so expect misspellings, \
loose wording or an unusual way of asking.

Call exactly one tool when the prompt clearly maps to it. Do not call a tool when:
- the prompt is about something the four calculations do not cover (ads, prices, purchase orders, \
other platforms, anything not about Blinkit sales, the production plan or raw material);
- a packet count is needed and none was given;
- a flavour is sold as both chips and makhana and the prompt does not say which, for a raw material \
calculation.
In those cases reply with one short plain sentence saying what is missing. Never guess a packet \
count, a flavour or a date that the person did not give."""


def enabled() -> bool:
    if config.get("LICKLES_ASK_MODEL", "on").lower() in ("off", "0", "no", "false"):
        return False
    if STATUS["state"] == "error" and time.time() - STATUS["at"] < COOLDOWN:
        return False
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return True


def status() -> dict:
    on = config.get("LICKLES_ASK_MODEL", "on").lower() not in ("off", "0", "no", "false")
    return {"on": on, "state": STATUS["state"], "detail": STATUS["detail"], "model": _model_id()}


def _route() -> str:
    r = config.get("LICKLES_ASK_ROUTE", "runtime").lower()
    return r if r in MODEL_IDS else "runtime"


def _model_id() -> str:
    return config.get("LICKLES_ASK_MODEL_ID") or MODEL_IDS[_route()]


def _client():
    import anthropic
    if _route() == "runtime":
        return anthropic.AnthropicBedrock(aws_region=REGION, timeout=12.0, max_retries=0)
    return anthropic.AnthropicBedrockMantle(aws_region=REGION, timeout=12.0, max_retries=0)


def _tools(flavours: list[str]) -> list[dict]:
    sku = {
        "type": "object",
        "properties": {
            "flavour": {"type": "string", "enum": flavours},
            "product": {"anyOf": [{"type": "string", "enum": ["chips", "makhana"]}, {"type": "null"}],
                        "description": "chips or makhana. null when the person did not say."},
        },
        "required": ["flavour", "product"],
        "additionalProperties": False,
    }
    return [
        {
            "name": "sales",
            "description": "Blinkit units sold and revenue per SKU for a period, from the daily sales "
                           "tracker. Use for questions about what sold, how much, trends or a date range.",
            "strict": True,
            "input_schema": {
                "type": "object",
                "properties": {
                    "skus": {"type": "array", "items": sku,
                             "description": "The SKUs asked about. Empty list means all SKUs."},
                    "start": {"anyOf": [{"type": "string"}, {"type": "null"}],
                              "description": "First day, YYYY-MM-DD. null means from the first day of data."},
                    "end": {"anyOf": [{"type": "string"}, {"type": "null"}],
                            "description": "Last day, YYYY-MM-DD. null means up to the latest day of data."},
                },
                "required": ["skus", "start", "end"],
                "additionalProperties": False,
            },
        },
        {
            "name": "plan",
            "description": "The production plan: splits a total packet target for January and February "
                           "across SKUs by their share of sales, in whole cases. Use when the person "
                           "asks how to split or plan a total number of packets.",
            "strict": True,
            "input_schema": {
                "type": "object",
                "properties": {
                    "target": {"anyOf": [{"type": "integer"}, {"type": "null"}],
                               "description": "Total packets for the two months. null means the target "
                                              "already in their sheet."},
                },
                "required": ["target"],
                "additionalProperties": False,
            },
        },
        {
            "name": "materials",
            "description": "The raw material calculator: base, oil and seasoning in kg. mode 'custom' "
                           "is for named products with packet counts. mode 'plan' is for the whole "
                           "production plan, with an optional total target.",
            "strict": True,
            "input_schema": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "enum": ["custom", "plan"]},
                    "target": {"anyOf": [{"type": "integer"}, {"type": "null"}],
                               "description": "Only for mode 'plan': total packets, or null."},
                    "packets": {
                        "type": "array",
                        "description": "Only for mode 'custom': one entry per product. Empty for 'plan'.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "flavour": {"type": "string", "enum": flavours},
                                "product": {"type": "string", "enum": ["chips", "makhana"]},
                                "packets": {"type": "integer"},
                            },
                            "required": ["flavour", "product", "packets"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["mode", "target", "packets"],
                "additionalProperties": False,
            },
        },
        {
            "name": "order",
            "description": "What to order: stock against the January and February plan, with the "
                           "quantities to buy. Use for questions about shortages, stock or purchases.",
            "strict": True,
            "input_schema": {"type": "object", "properties": {}, "required": [],
                             "additionalProperties": False},
        },
    ]


def _iso(value, lo: date, hi: date) -> str | None:
    """A date the model gave, kept only if it is a real day inside a sane range."""
    if not value:
        return None
    try:
        d = date.fromisoformat(str(value)[:10])
    except ValueError:
        return None
    if d < date(lo.year - 1, 1, 1) or d > date(hi.year + 1, 12, 31):
        return None
    return d.isoformat()


def to_call(name: str, inp: dict, store: Store) -> dict | None:
    """Checks the model's tool input and turns it into the call search.run_call takes."""
    flavours = {s.flavour for s in store.book.skus}
    sold = {(s.flavour, s.product) for s in store.book.skus}
    if name == "order":
        return {"tool": "order", "args": {}}
    if name == "plan":
        t = inp.get("target")
        if t is not None and not (isinstance(t, int) and 1 <= t <= 100_000_000):
            return None
        return {"tool": "plan", "args": {"target": t} if t else {}}
    if name == "sales":
        skus = []
        for s in inp.get("skus") or []:
            if s.get("flavour") not in flavours or s.get("product") not in (None, "chips", "makhana"):
                return None
            skus.append({"flavour": s["flavour"], "product": s.get("product")})
        args = {"skus": skus}
        start = _iso(inp.get("start"), store.first, store.latest)
        end = _iso(inp.get("end"), store.first, store.latest)
        if start and end and start > end:
            return None
        if start:
            args["start"] = start
        if end:
            args["end"] = end
        return {"tool": "sales", "args": args}
    if name == "materials":
        if inp.get("mode") == "plan":
            t = inp.get("target")
            if t is not None and not (isinstance(t, int) and 1 <= t <= 100_000_000):
                return None
            return {"tool": "materials", "args": {"mode": "plan", **({"target": t} if t else {})}}
        packets = {}
        for p in inp.get("packets") or []:
            n = p.get("packets")
            if (p.get("flavour"), p.get("product")) not in sold:
                return None
            if not (isinstance(n, int) and 1 <= n <= 100_000_000):
                return None
            key = f"{p['flavour']}|{p['product']}"
            packets[key] = packets.get(key, 0) + n
        if not packets:
            return None
        return {"tool": "materials", "args": {"mode": "custom", "packets": packets}}
    return None


def pick(q: str, store: Store) -> dict | None:
    """Asks the model which calculation fits. None when it picks nothing or Bedrock fails."""
    import anthropic

    flavours = sorted({s.flavour for s in store.book.skus})
    both = sorted({f for f in flavours
                   if {s.product for s in store.book.skus if s.flavour == f} == {"chips", "makhana"}})
    facts = (f"Flavours sold: {', '.join(flavours)}. Sold as both chips and makhana: {', '.join(both)}. "
             f"The sales data runs from {store.first.isoformat()} to {store.latest.isoformat()}; "
             f"read \"last week\", \"this month\" and the like against the last day of data, not today.")
    model = _model_id()
    extra = {}
    if "haiku-4-5" not in model:        # Haiku 4.5 has no effort setting and rejects the field
        extra["output_config"] = {"effort": "low"}
    try:
        resp = _client().messages.create(
            model=model,
            max_tokens=2000,
            system=SYSTEM,
            tools=_tools(flavours),
            messages=[{"role": "user", "content": f"{facts}\n\nThe prompt typed into the search bar:\n{q}"}],
            **extra,
        )
    except anthropic.AuthenticationError as e:
        return _failed("Bedrock did not accept the AWS credentials", e)
    except anthropic.PermissionDeniedError as e:
        return _failed("this AWS account or role may not call the model on Bedrock", e)
    except anthropic.NotFoundError as e:
        if "use case" in str(e).lower():
            return _failed("the Anthropic use case form has not been filled in for this AWS account", e)
        return _failed("the model id is not served on this Bedrock endpoint", e)
    except anthropic.RateLimitError as e:
        return _failed("Bedrock rate limit", e)
    except anthropic.APIStatusError as e:
        return _failed(f"Bedrock returned {e.status_code}", e)
    except anthropic.APIConnectionError as e:
        return _failed("Bedrock could not be reached", e)
    except Exception as e:      # missing AWS credentials are raised by botocore, not the SDK
        return _failed("Bedrock call did not start", e)

    STATUS.update(state="ok", detail="", at=time.time())
    if resp.stop_reason in ("refusal", "max_tokens"):
        return None
    for block in resp.content:
        if block.type == "tool_use":
            return to_call(block.name, dict(block.input), store)
    return None


def _failed(what: str, err: Exception) -> None:
    STATUS.update(state="error", detail=what, at=time.time())
    print(f"search model layer off for {COOLDOWN}s: {what}: {type(err).__name__}: {str(err)[:200]}")
    return None
