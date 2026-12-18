"""Latvia (LV) audiovisual law adapter.

Wires saeima.lv, likumi.lv, vestnesis.lv and neplp.lv.
Seed checks:
- Electronic Mass Media Law amendments & NEPLP decisions (LV355 / LV358).
- Mandatory annex-diff gate so schedule/channel annex edits cannot be skipped.
"""

import json
import re
from datetime import date

from nb_law_routes.countries.base import (
    classify_stage,
    fingerprint_passages,
    validate_stage,
    verify_fingerprints,
)
from nb_law_routes.sources import Review, digest, norm, require

LIKUMI_ID_RE = re.compile(r"^[1-9][0-9]{0,8}$")
VESTNESIS_OP_RE = re.compile(r"^[12][0-9]{3}/[0-9]{1,3}\.[0-9A-Za-z-]+$")


def likumi_url(doc_id):
    text = str(doc_id).strip()
    require(LIKUMI_ID_RE.fullmatch(text), f"Expected numeric likumi.lv document ID, got {doc_id!r}")
    return f"https://likumi.lv/ta/id/{text}"


def vestnesis_url(op_id):
    text = str(op_id).strip()
    require(
        VESTNESIS_OP_RE.fullmatch(text),
        f"Expected vestnesis.lv OP identifier like 2026/123.4, got {op_id!r}",
    )
    return f"https://www.vestnesis.lv/op/{text}"


def neplp_url(path=""):
    return f"https://www.neplp.lv/lv/{str(path).lstrip('/')}"


def saeima_url(path=""):
    return f"https://www.saeima.lv/{str(path).lstrip('/')}"


def resolve(*, likumi_id=None, vestnesis_op=None, neplp_path="", saeima_path=""):
    """Build explicit official Latvian primary-source URLs."""
    urls = {
        "neplp": neplp_url(neplp_path),
        "saeima": saeima_url(saeima_path),
    }
    if likumi_id is not None:
        urls["likumi"] = likumi_url(likumi_id)
    if vestnesis_op is not None:
        urls["vestnesis"] = vestnesis_url(vestnesis_op)
    return {"country": "LV", "urls": urls}


def read(record):
    """Validate a structured Latvian legal/NEPLP record (LV355 / LV358 schema)."""
    require(isinstance(record, dict), "Expected a dictionary for Latvian instrument record")
    for key in ("id", "title", "authority", "legal_stage", "source_url"):
        require(
            isinstance(record.get(key), str) and record[key].strip(),
            f"Missing required Latvian schema field {key!r}",
        )
    validate_stage(record["legal_stage"])
    url = record["source_url"].strip()
    require(
        url.startswith("https://")
        and any(
            host in url
            for host in ("likumi.lv", "vestnesis.lv", "neplp.lv", "saeima.lv")
        ),
        "Latvian source_url must point to an official LV host (likumi.lv/vestnesis.lv/neplp.lv/saeima.lv)",
    )
    if "annex" in record and record["annex"] is not None:
        require(isinstance(record["annex"], list), "Latvian annex field must be a list of row dicts")
    return dict(record)


def _index_annex(rows, key, label):
    require(isinstance(rows, list) and len(rows) > 0, f"{label} annex is missing or empty")
    indexed = {}
    for row in rows:
        require(isinstance(row, dict) and key in row and str(row[key]).strip(), f"Bad row in {label} annex")
        k = norm(str(row[key]))
        require(k not in indexed, f"Duplicate annex key {k!r} in {label}")
        indexed[k] = {
            str(col): norm(str(val)) if isinstance(val, str) else val
            for col, val in sorted(row.items())
        }
    return indexed


def _annex_digest(indexed):
    payload = json.dumps(indexed, sort_keys=True, ensure_ascii=False)
    return digest(payload)


def compare(before_rows, after_rows, *, key="id"):
    """Mandatory annex-diff gate comparing two Latvian annex snapshots."""
    before = _index_annex(before_rows, key, "before")
    after = _index_annex(after_rows, key, "after")
    before_keys = set(before)
    after_keys = set(after)
    added = sorted(after_keys - before_keys)
    removed = sorted(before_keys - after_keys)
    modified = {}
    unchanged = []
    for k in sorted(before_keys & after_keys):
        if before[k] != after[k]:
            cols = sorted(set(before[k]) | set(after[k]))
            modified[k] = {
                c: {"before": before[k].get(c), "after": after[k].get(c)}
                for c in cols
                if before[k].get(c) != after[k].get(c)
            }
        else:
            unchanged.append(k)
    has_diff = bool(added or removed or modified)
    return {
        "country": "LV",
        "gate": "annex-diff",
        "action": "REVIEW" if has_diff else "MATCH",
        "added": added,
        "removed": removed,
        "modified": modified,
        "unchanged_count": len(unchanged),
        "before_sha256": _annex_digest(before),
        "after_sha256": _annex_digest(after),
    }


def check(record, *, as_of, prior_annex=None, annex_key="id"):
    """Validate stage and execute annex-diff gate when annex data is present."""
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    rec = read(record)
    stage = classify_stage(
        declared_stage=rec["legal_stage"],
        as_of=as_of,
        commencement=rec.get("commencement_date"),
        repealed_on=rec.get("repealed_date"),
    )
    annex_result = None
    if prior_annex is not None:
        if not rec.get("annex"):
            raise Review("Annex comparison requested but current record annex is missing")
        annex_result = compare(prior_annex, rec["annex"], key=annex_key)

    action = stage["action"]
    if annex_result and annex_result["action"] == "REVIEW":
        action = "REVIEW"

    return {
        "country": "LV",
        "id": rec["id"],
        "title": rec["title"],
        "authority": rec["authority"],
        "source_url": rec["source_url"],
        "as_of": as_of.isoformat(),
        "action": action,
        "stage": stage,
        "annex_diff": annex_result,
    }


def fingerprints(passages, expected=None):
    if expected is None:
        return fingerprint_passages(passages)
    return verify_fingerprints(passages, expected)


# ---------------------------------------------------------------------------
# likumi.lv HTML parser (official consolidated texts, Latvijas Vēstnesis)
# ---------------------------------------------------------------------------

from html.parser import HTMLParser  # noqa: E402

PANTS_RE = re.compile(r"(?<![0-9])([1-9][0-9]{0,3})\.\s*(?:\^\s*([0-9]{1,2}))?\s*pants\.\s*")
META_LABELS = {
    "Izdevējs": "issuer",
    "Veids": "type",
    "Pieņemts": "adopted",
    "Stājas spēkā": "in_force_from",
    "Zaudē spēku": "repealed_from",
    "Zaudējis spēku": "repealed_from",
    "Publicēts": "published",
    "Statuss": "status",
    "Redakcija spēkā": "version_in_force",
}
# Some copies render article numbers such as 21.<sup>3</sup> as Unicode superscripts
# ("21. ³ pants."); map them to the ^n form the article splitter expects.
_SUPERSCRIPTS = {ord(c): "^" + str(i) for i, c in enumerate("⁰¹²³⁴⁵⁶⁷⁸⁹")}
LV_DATE = re.compile(r"([0-3][0-9])\.([01][0-9])\.([12][0-9]{3})\.?")


class _LikumiText(HTMLParser):
    """Flatten likumi.lv HTML to text, keeping <sup>n</sup> numbering as ^n."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.hide, self.sup, self.title, self._in_title = [], 0, False, "", False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "template", "svg"):
            self.hide += 1
        elif tag == "sup":
            self.sup = True
        elif tag == "title":
            self._in_title = True
        elif tag in ("p", "div", "br", "tr", "li", "h1", "h2", "h3", "td"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "template", "svg") and self.hide:
            self.hide -= 1
        elif tag == "sup":
            self.sup = False
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self.hide:
            return
        self.parts.append("^" + data.strip() if self.sup and data.strip().isdigit() else data)


def _lv_date(text):
    m = LV_DATE.search(text or "")
    return f"{m[3]}-{m[2]}-{m[1]}" if m else None


def parse_likumi_html(raw_html):
    """Parse a saved or live likumi.lv page: title, metadata, numbered panti, transitional rules.

    Fields the page does not show are returned as None. Missing structure means REVIEW,
    never a guessed value.
    """
    if isinstance(raw_html, bytes):
        raw_html = raw_html.decode("utf-8", "replace")
    require(isinstance(raw_html, str) and raw_html.strip(), "Empty likumi.lv page")
    p = _LikumiText()
    p.feed(raw_html.translate(_SUPERSCRIPTS))
    p.close()
    raw_lines = [norm(x) for x in "".join(p.parts).split("\n")]
    split_re = re.compile(
        r"(?=(?:Izdevējs|Veids|Pieņemts|Stājas spēkā|Zaudē spēku|Zaudējis spēku|"
        r"Publicēts|Statuss|Redakcija spēkā|Tēma):)"
    )
    lines = []
    for rl in raw_lines:
        if not rl:
            continue
        for chunk in split_re.split(rl):
            c = norm(chunk)
            if c:
                lines.append(c)
    text = "\n".join(lines)
    flat = norm(text)

    meta = {v: None for v in META_LABELS.values()}
    for line in lines:
        for label, key in META_LABELS.items():
            if line.startswith(label + ":") and meta[key] is None:
                meta[key] = norm(line[len(label) + 1:]) or None
    for key in ("adopted", "in_force_from", "repealed_from", "version_in_force"):
        if meta[key]:
            meta[key + "_iso"] = _lv_date(meta[key])

    title = norm(p.title.split("|")[0]) if p.title.strip() else None
    if not title:
        title = next((ln for ln in lines if ln.endswith("likums")), None)

    # Split numbered articles. Transitional provisions start at 'Pārejas noteikumi'.
    body, _, transitional = flat.partition("Pārejas noteikumi")
    marks = list(PANTS_RE.finditer(body))
    articles = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(body)
        number = m[1] + (f"^{m[2]}" if m[2] else "")
        articles.append({"number": number, "text": norm(body[m.end():end]),
                         "sha256": digest(norm(body[m.end():end]))})
    numbers = [a["number"] for a in articles]
    duplicates = sorted({n for n in numbers if numbers.count(n) > 1})
    amendment_refs = sorted(set(re.findall(r"(?:Grozīts|grozīts|Ar grozījumiem)[^.]{0,120}?"
                                           r"([0-3][0-9]\.[01][0-9]\.[12][0-9]{3}\.)", flat)))
    status = meta.get("status")
    if status is None:
        if "Zaudējis spēku" in flat and meta.get("repealed_from"):
            status = "Zaudējis spēku"
        elif "Spēkā esošs" in flat:
            status = "Spēkā esošs"
    problems = []
    if not articles:
        problems.append("No numbered 'N. pants.' units found")
    if duplicates:
        problems.append(f"Duplicate article numbers {duplicates}: possible version mix")
    if not title:
        problems.append("No document title found")
    return {
        "country": "LV",
        "title": title,
        "status": status,
        "metadata": meta,
        "articles": articles,
        "article_count": len(articles),
        "transitional_provisions": norm(transitional) or None,
        "transitional_items": len(re.findall(r"(?<![0-9])[1-9][0-9]{0,2}\. ", transitional)),
        "amendment_dates_mentioned": amendment_refs,
        "page_sha256": digest(raw_html),
        "action": "REVIEW" if problems else "PARSED",
        "problems": problems,
    }


# ---------------------------------------------------------------------------
# Saeima procedure: urgency status and readings (stage tracking)
# ---------------------------------------------------------------------------

SAEIMA_EVENTS = (
    "submitted",
    "referred_to_committee",
    "urgency_granted",
    "urgency_revoked",
    "first_reading",
    "second_reading",
    "third_reading",
    "adopted",
    "returned_by_president",
    "proclaimed",
    "published",
)


def saeima_stage(events, *, as_of=None):
    """Track a Saeima bill from dated events. Urgency revoked means three readings apply.

    Each event: {"date": "YYYY-MM-DD", "event": one of SAEIMA_EVENTS, "document": "..."}.
    """
    require(isinstance(events, list) and events, "No Saeima events supplied")
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    clean = []
    for ev in events:
        require(isinstance(ev, dict) and ev.get("event") in SAEIMA_EVENTS,
                f"Unknown Saeima event {ev!r}")
        d = date.fromisoformat(ev["date"])
        if as_of is None or d <= as_of:
            clean.append((d, SAEIMA_EVENTS.index(ev["event"]), ev))
    clean.sort(key=lambda x: (x[0], x[1]))
    urgency = None
    for _, _, ev in clean:
        if ev["event"] == "urgency_granted":
            urgency = ("urgent", ev)
        elif ev["event"] == "urgency_revoked":
            urgency = ("revoked", ev)
    readings_needed = 2 if urgency and urgency[0] == "urgent" else 3
    done = [ev["event"] for _, _, ev in clean]
    readings_done = sum(e in done for e in ("first_reading", "second_reading", "third_reading"))
    if "published" in done:
        stage = "published"
    elif "proclaimed" in done:
        stage = "assented"
    elif "returned_by_president" in done and done.index("returned_by_president") == len(done) - 1:
        stage = "tabled"
    elif "adopted" in done or readings_done >= readings_needed:
        stage = "adopted"
    else:
        stage = "tabled"
    warnings = []
    if urgency and urgency[0] == "revoked":
        warnings.append(
            f"Urgency revoked by {urgency[1].get('document') or 'a later decision'}: "
            "the bill needs three readings; do not project a two-reading timetable."
        )
    if urgency and urgency[0] == "urgent" and readings_done >= 2 and "adopted" not in done:
        warnings.append("Two readings recorded under urgency; confirm the final vote record.")
    return {
        "country": "LV",
        "stage": stage,
        "urgency": urgency[0] if urgency else "none",
        "urgency_source": urgency[1].get("document") if urgency else None,
        "readings_needed": readings_needed,
        "readings_done": readings_done,
        "events_considered": [ev for _, _, ev in clean],
        "action": "WATCH" if stage in ("tabled", "adopted") else "REVIEW",
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Recorded example: bill 1454/Lp14 and the decision revoking its urgency (1133/Lm14)
# ---------------------------------------------------------------------------


SAEIMA_1454_LP14 = {
    "bill": "1454/Lp14",
    "title": "Grozījumi Elektronisko plašsaziņas līdzekļu likumā",
    "law": "https://likumi.lv/doc.php?id=214039",
    "submitted_by": "Ministru kabinets",
    "committee": "Cilvēktiesību un sabiedrisko lietu komisija",
    "events": [
        {"date": "2026-07-15", "event": "submitted", "document": "5130 (Prezidijs 2026-07-22: 5130A)"},
        {"date": "2026-07-23", "event": "referred_to_committee", "document": "1454/Lp14"},
        {"date": "2026-09-17", "event": "first_reading", "document": "5291, 5291A (urgency letter)"},
        {"date": "2026-10-08", "event": "urgency_revoked", "document": "1133/Lm14"},
        {"date": "2026-10-08", "event": "second_reading", "document": "5130B"},
    ],
    "read": {
        "1454/Lp14": {
            "read_on": "2026-12-18",
            "live_verified": True,
            "url": "https://titania.saeima.lv/LIVS14/saeimalivs14.nsf/0/0A55B7056D852697C2258E35003ADF46?OpenDocument",
            "source": "Saeima LIVS live bill page (webPhase7 'Uz 3. lasījumu', status '3. lasījums', 16,957 bytes, HTTP 200 on 2026-12-18)",
        },
        "1133/Lm14": {
            "read_on": "2026-12-18",
            "copy_dated": "2026-12-18",
            "source": "Saeima LIVS draft-decision page (titania.saeima.lv): submitted "
            "7 October 2026, decided at the sitting of 8 October 2026, result "
            "'Pieņemts', document 5484",
        },
    },
    "not_recorded": [
        "Urgency request letter 5291A ('Vēstule par likumprojekta steidzamību: komisija lūdz "
        "atzīt par steidzamu') sits under the 17 September 2026 first reading; exact floor vote "
        "minute on urgency grant is in the 17 September 2026 stenogram.",
        "Third reading: proposals were due by 22 October 2026; live LIVS check on 18 December "
        "2026 confirms bill 1454/Lp14 remains in webPhase7 ('3. lasījums') with no third-reading "
        "date or vote recorded yet.",
        "Not to be confused with the amending law adopted on 22 October 2026 (likumi.lv "
        "372067, Latvijas Vēstnesis 213, 4 November 2026, OP 2026/213.6, in force 5 November "
        "2026). The Saeima's own notice of 21 October 2026 lists bill 1200/Lp14 for that day's "
        "final reading.",
    ],
}


def saeima_1454_lp14(as_of="2026-12-18"):
    """Run the stage tracker on the recorded official events for bill 1454/Lp14."""
    out = saeima_stage(SAEIMA_1454_LP14["events"], as_of=as_of)
    out.update({
        "bill": SAEIMA_1454_LP14["bill"],
        "title": SAEIMA_1454_LP14["title"],
        "livs_url": SAEIMA_1454_LP14["read"]["1454/Lp14"]["url"],
        "sources_read": SAEIMA_1454_LP14["read"],
        "not_recorded": SAEIMA_1454_LP14["not_recorded"],
        "next": "Verified live on titania.saeima.lv (webPhase7, UNID 0A55B7056D852697C2258E35003ADF46) "
        "on 18 December 2026: bill 1454/Lp14 awaits third reading (proposals deadline 22 October "
        "2026 passed; no third-reading vote recorded yet).",
    })
    return out


def check_live(fetch, as_of="2026-12-18"):
    """Live check of likumi.lv 214039 alongside the recorded Saeima 1454/Lp14 tracker."""
    raw = fetch(likumi_url("214039"))
    parsed = parse_likumi_html(raw)
    bill = saeima_1454_lp14(as_of=as_of)
    return {
        "country": "LV",
        "as_of": as_of.isoformat() if hasattr(as_of, "isoformat") else str(as_of),
        "action": "REVIEW" if parsed["action"] == "REVIEW" else bill["action"],
        "consolidated_act": {
            "url": likumi_url("214039"),
            "title": parsed["title"],
            "status": parsed["status"],
            "metadata": parsed["metadata"],
            "article_count": parsed["article_count"],
            "transitional_items": parsed["transitional_items"],
            "page_sha256": parsed["page_sha256"],
        },
        "pending_bill_1454_lp14": bill,
    }
