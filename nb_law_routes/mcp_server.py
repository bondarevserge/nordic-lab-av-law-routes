"""Model Context Protocol server over stdio (JSON-RPC 2.0, one message per line), stdlib only.

Run: python3 -m nb_law_routes mcp

Tools never claim more than they checked. Live tools are off unless the caller passes
"live": true; a blocked or failed fetch is returned as such, never replaced by a fixture.
"""

import json
import sys
from datetime import date

from . import __version__, benchmark, checks, link_healer, lineage, transition
from .countries import se
from .rules import evaluate, load_route
from .sources import Review, Sources, classify_error

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
SERVER_INFO = {"name": "nordic-baltic-law-routes", "version": __version__}
INSTRUCTIONS = (
    "Deterministic checks of Nordic-Baltic statutory sources. Outputs state alignment with "
    "retrieved primary texts only. Not legal advice and not an assessment of transposition. "
    "ABSTAIN and REVIEW are answers: report them, do not fill the gap."
)

LIVE = {"type": "boolean", "default": False,
        "description": "Fetch official sources now. Off by default."}
AS_OF = {"type": "string", "description": "Point in time, YYYY-MM-DD (default: today)"}

TOOLS = [
    {
        "name": "verify_citation",
        "description": "Resolve a legal citation (CELEX, EU act, SFS, LOV/FOR, Finlex number, "
        "Danish act, HUDOC item id or a URL) to persistent official addresses. With live, "
        "fetch and check each address.",
        "inputSchema": {"type": "object", "properties": {
            "citation": {"type": "string"}, "live": LIVE}, "required": ["citation"]},
    },
    {
        "name": "check_country_route",
        "description": "Run a country check: dk (Folketing ODA + retsinformation.dk + SLKS), "
        "no (Lovdata + Stortinget step 5 'LOV'), se (Riksdagen + SFS 2026:1903), fi-1230 "
        "(Finlex AKN), fi-screening (offline decision route; pass facts).",
        "inputSchema": {"type": "object", "properties": {
            "country": {"type": "string", "enum": ["dk", "no", "se", "fi-1230", "fi-screening"]},
            "as_of": AS_OF, "live": LIVE,
            "facts": {"type": "object", "description": "fi-screening only: decision, "
                      "screening, pending (YYYY-MM-DD), waiver (none|granted)"}},
            "required": ["country"]},
    },
    {
        "name": "trace_implementing_lineage",
        "description": "Implementing-measure and commencement lineage of an EU act (CELEX) "
        "across DK, FI, NO (EEA), SE, LV, LT, EE. Not a transposition-compliance assessment.",
        "inputSchema": {"type": "object", "properties": {
            "celex": {"type": "string"}, "as_of": AS_OF,
            "countries": {"type": "array", "items": {"type": "string"}}, "live": LIVE},
            "required": ["celex"]},
    },
    {
        "name": "decide_transition",
        "description": "Which regime governs at a point in time, or whether a report is due. "
        "Abstains when a decision-changing date is missing.",
        "inputSchema": {"type": "object", "properties": {
            "rule": {"type": "string", "enum": sorted(transition.PRESETS)},
            "facts": {"type": "object", "properties": {
                k: {"type": "string"} for k in transition.DATE_FACTS}},
            "as_of": AS_OF,
            "question": {"type": "string", "enum": ["regime", "reporting"], "default": "regime"}},
            "required": ["rule"]},
    },
    {
        "name": "heal_legal_link",
        "description": "Detect false-200 pages (HUDOC application shell), HTTP 202 bot "
        "challenges (EUR-Lex), archive stubs and legacy Finlex/SFS links; propose persistent "
        "official addresses.",
        "inputSchema": {"type": "object", "properties": {
            "url": {"type": "string"}, "live": LIVE}, "required": ["url"]},
    },
    {
        "name": "run_benchmark",
        "description": "Run benchmark v2 offline: " + benchmark.TITLE + ".",
        "inputSchema": {"type": "object", "properties": {
            "detail": {"type": "boolean", "default": False}}},
    },
]


def _as_of(value):
    return date.fromisoformat(value) if value else date.today()


def _live_call(fn, *, robots=False):
    sources = Sources(robots=robots)
    try:
        out = fn(sources)
    except (OSError, Review, ValueError, KeyError) as exc:
        out = dict(action="UNVERIFIED", **classify_error(exc),
                   note="Live check did not complete. Nothing was substituted.")
    if isinstance(out, dict) and sources.manifest:
        out["sources"] = sources.manifest
    return out


def tool_verify_citation(args):
    res = link_healer.resolve_citation(args["citation"])
    if args.get("live") and res.get("candidates"):
        def run(sources):
            get = link_healer.sources_get(sources)
            res["checks"] = [link_healer.heal(c["url"] if isinstance(c, dict) else c, get)
                             for c in res["candidates"]]
            return res
        return _live_call(run, robots=True)
    if args.get("live") and str(args["citation"]).startswith("http"):
        return _live_call(lambda s: link_healer.heal(args["citation"],
                                                    link_healer.sources_get(s)), robots=True)
    return res


def tool_check_country_route(args):
    country, as_of = args["country"], _as_of(args.get("as_of"))
    if country == "fi-screening":
        facts = {k: v for k, v in (args.get("facts") or {}).items() if v is not None}
        return evaluate(load_route(), facts)
    if not args.get("live"):
        return {
            "action": "NOT_RUN",
            "country": country,
            "note": "Offline call: pass live=true to fetch the official sources. No result "
            "is reported without a fetch.",
        }
    fns = {
        "dk": lambda s: checks.denmark(s),
        "no": lambda s: checks.norway(s, as_of),
        "se": lambda s: se.check_live(s, as_of),
        "fi-1230": lambda s: checks.finland_investment_act(s, as_of),
    }
    return _live_call(fns[country])


def tool_trace_implementing_lineage(args):
    kw = dict(as_of=args.get("as_of"), countries=args.get("countries"))
    if args.get("live"):
        return _live_call(lambda s: lineage.lineage(args["celex"], fetch=s, **kw))
    return lineage.lineage(args["celex"], **kw)


def tool_decide_transition(args):
    return transition.decide_transition(args["rule"], args.get("facts"),
                                        as_of=args.get("as_of"),
                                        question=args.get("question", "regime"))


def tool_heal_legal_link(args):
    if args.get("live"):
        return _live_call(lambda s: link_healer.heal(args["url"], link_healer.sources_get(s)),
                          robots=True)
    return link_healer.propose(args["url"])


def tool_run_benchmark(args):
    report = benchmark.run_benchmark()
    if not args.get("detail"):
        report = {k: v for k, v in report.items() if k != "traps"} | {
            "traps": [{k: t[k] for k in ("trap", "name", "system_passed", "naive_passed",
                                         "total")} for t in report["traps"]]}
    return report


HANDLERS = {
    "verify_citation": tool_verify_citation,
    "check_country_route": tool_check_country_route,
    "trace_implementing_lineage": tool_trace_implementing_lineage,
    "decide_transition": tool_decide_transition,
    "heal_legal_link": tool_heal_legal_link,
    "run_benchmark": tool_run_benchmark,
}


def _error(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def handle(msg):
    """Handle one decoded JSON-RPC message. Returns a response dict or None (notification)."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return _error(msg.get("id") if isinstance(msg, dict) else None, -32600,
                      "Invalid Request")
    method, mid = msg["method"], msg.get("id")
    is_note = "id" not in msg
    params = msg.get("params") or {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        version = asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
        result = {"protocolVersion": version,
                  "capabilities": {"tools": {"listChanged": False}},
                  "serverInfo": SERVER_INFO, "instructions": INSTRUCTIONS}
    elif method.startswith("notifications/"):
        return None
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        name = params.get("name")
        if name not in HANDLERS:
            return None if is_note else _error(mid, -32602, f"Unknown tool: {name}")
        args = params.get("arguments") or {}
        try:
            out = HANDLERS[name](args)
            is_error = False
        except (Review, ValueError, KeyError, TypeError) as exc:
            out = {"action": "REVIEW", "error": f"{type(exc).__name__}: {exc}"}
            is_error = True
        result = {"content": [{"type": "text",
                               "text": json.dumps(out, ensure_ascii=False, indent=2)}],
                  "isError": is_error}
    else:
        return None if is_note else _error(mid, -32601, f"Method not found: {method}")
    return None if is_note else {"jsonrpc": "2.0", "id": mid, "result": result}


def serve(stdin=None, stdout=None):
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            resp = _error(None, -32700, "Parse error")
        else:
            if isinstance(msg, list):
                resp = [r for r in (handle(m) for m in msg) if r is not None] or None
            else:
                resp = handle(msg)
        if resp is not None:
            stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            stdout.flush()
    return 0


def main():
    # Keep stdout for protocol messages only.
    return serve()
