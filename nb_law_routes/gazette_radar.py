"""Gazette and parliament radar: report legislative stage changes with verbatim evidence.

Rules the radar keeps:
- explicit host allowlist (official parliaments, gazettes and the EU Publications Office);
- one wall-clock budget for the whole run (default 300 s); watches not reached are
  reported as SKIPPED_BUDGET, never as "no change";
- a change is reported only when the stage differs from the stage stored in the prior-run
  state file, so repeated runs do not repeat the same news;
- every reported stage carries an evidence_quote of at least 20 characters that occurs
  verbatim in the fetched body, together with the SHA-256 of that body. No quote, no claim.
"""

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from . import checks, denmark
from .countries import lv, se
from .sources import Page, Review, classify_error, norm, require, sha256_bytes

RADAR_HOSTS = frozenset({
    "oda.ft.dk",
    "data.stortinget.no",
    "data.riksdagen.se",
    "likumi.lv",
    "publications.europa.eu",
})
BUDGET_SECONDS = 300
MIN_QUOTE = 20
STATE_FILE = "PRIOR_RUN_STATE.json"


def _text(body):
    raw = body.decode("utf-8", "replace") if isinstance(body, bytes) else body
    return norm(raw), norm(Page(raw).text) if "<" in raw[:2000] else norm(raw)


def quote_in_body(quote, body):
    """True when the quote occurs verbatim (after whitespace normalisation) in the body."""
    if not quote or len(norm(quote)) < MIN_QUOTE:
        return False
    raw, text = _text(body)
    q = norm(quote)
    if q in raw or q in text:
        return True
    try:  # JSON bodies may escape characters; compare against the decoded string values
        values = []

        def walk(node):
            if isinstance(node, dict):
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)
            elif isinstance(node, str):
                values.append(node)

        walk(json.loads(body))
        return any(q in norm(v) for v in values)
    except ValueError:
        return False


def _stortinget(body):
    case = checks.parse_stortinget_case(body)
    stage = "assented" if case["assent_recorded"] else (
        "adopted" if case["second_reading_date"] else "tabled")
    return stage, case["reference"], {"second_reading_date": case["second_reading_date"]}


def _oda(body):
    row = json.loads(body)
    row = row.get("value", [row])[0] if isinstance(row.get("value"), list) else row
    status = (row.get("Sagsstatus") or {}).get("status") or ""
    title = norm(str(row.get("titel") or ""))
    stage = {"Stadfæstet": "assented", "Bortfaldet": "lapsed", "Vedtaget": "adopted",
             "Fremsat": "tabled"}.get(status, "unknown")
    quote = title if len(title) >= MIN_QUOTE else f'"status": "{status}"'
    return stage, quote, {"status": status, "law_number": row.get("lovnummer")}


def _riksdagen_list(sfs_id):
    def extract(body):
        hit = se.parse_dokumentlista(body, sfs_id)
        return "published", f"t.o.m. SFS {sfs_id}", {"base_act": hit["beteckning"]}
    return extract


def _likumi(body):
    parsed = lv.parse_likumi_html(body)
    status = parsed.get("status") or ""
    low = status.casefold()
    if low.startswith("spēkā esoš"):
        stage = "in-force"
    elif "zaudējis spēku" in low or low.startswith("nav spēkā"):
        stage = "repealed"
    else:
        stage = "unknown"
    quote = parsed.get("title") or ""
    return stage, quote, {"status": status}


WATCHES = [
    {
        "id": "no-lovvedtak-2-2026-2027",
        "url": checks.NO_STORTINGET_SAK_URL,
        "extract": _stortinget,
        "what": "Norway, Lovvedtak 2 (2026-2027): step 5 'LOV' (royal assent)",
    },
    {
        "id": "dk-l159-2023-24",
        "url": f"{denmark.ODA}({checks.DK_L159_SAG})?$expand=Periode,Sagsstatus",
        "extract": _oda,
        "what": "Denmark, L 159 (2023-24) case status",
    },
    {
        "id": "se-sfs-2026-1903",
        "url": se.riksdagen_search_url("2026:1903"),
        "extract": _riksdagen_list("2026:1903"),
        "what": "Sweden, consolidation of SFS 2026:1903 into YGL",
    },
    {
        "id": "lv-likumi-214039",
        "url": "https://likumi.lv/ta/id/214039",
        "extract": _likumi,
        "what": "Latvia, Electronic Mass Media Law status on Likumi.lv",
    },
]


def load_state(path):
    p = Path(path)
    if not p.exists():
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    require(isinstance(data, dict), "Prior-run state must be a JSON object")
    return data


def run(fetch, *, state_path=STATE_FILE, budget=BUDGET_SECONDS, watches=None,
        clock=time.monotonic, write_state=True):
    """Run all watches within the budget. fetch(url) -> bytes (Sources instance in live use)."""
    watches = WATCHES if watches is None else watches
    for w in watches:
        host = urlparse(w["url"]).hostname
        require(host in RADAR_HOSTS, f"Radar host not allowlisted: {host}")
    prior = load_state(state_path) if state_path else {}
    start = clock()
    events, state = [], dict(prior)
    for w in watches:
        if clock() - start >= budget:
            events.append({"id": w["id"], "action": "SKIPPED_BUDGET", "what": w["what"]})
            continue
        row = {"id": w["id"], "what": w["what"], "url": w["url"],
               "checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        try:
            body = fetch(w["url"])
        except (OSError, Review, ValueError) as exc:
            events.append(dict(row, action="UNVERIFIED", **classify_error(exc)))
            continue
        row["body_sha256"] = sha256_bytes(body if isinstance(body, bytes) else body.encode())
        try:
            stage, quote, extra = w["extract"](body)
        except (Review, ValueError, KeyError, TypeError) as exc:
            events.append(dict(row, action="REVIEW", reason=f"Extractor failed: {exc}"))
            continue
        row.update(stage=stage, evidence_quote=quote, details=extra)
        if not quote_in_body(quote, body):
            events.append(dict(row, action="REVIEW",
                               reason="Evidence quote is shorter than 20 characters or not "
                               "found verbatim in the fetched body; no stage is claimed."))
            continue
        before = (prior.get(w["id"]) or {}).get("stage")
        if before is None:
            row["action"] = "BASELINE"
        elif before != stage:
            row["action"] = "STAGE_CHANGED"
            row["previous_stage"] = before
        else:
            row["action"] = "NO_CHANGE"
        state[w["id"]] = {"stage": stage, "body_sha256": row["body_sha256"],
                          "evidence_quote": quote, "checked_utc": row["checked_utc"]}
        events.append(row)
    out = {
        "elapsed_seconds": round(clock() - start, 3),
        "budget_seconds": budget,
        "events": events,
        "changes": [e for e in events if e["action"] == "STAGE_CHANGED"],
    }
    if write_state and state_path:
        Path(state_path).write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n",
                                    encoding="utf-8")
    return out
