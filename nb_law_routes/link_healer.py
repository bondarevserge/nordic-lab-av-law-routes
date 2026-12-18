"""Legal-link healer: detect citation rot that still answers "200 OK" and propose persistent URIs.

Patterns handled:
- HUDOC: the public URL returns the single-page-application shell (about 16-17 KB of HTML)
  with HTTP 200 whatever the item. The judgment text is checked through the HUDOC conversion
  endpoint for the item id instead.
- EUR-Lex: an HTTP 202 answer is a bot-protection challenge, never the act. The act is
  resolved through its CELEX URI in the Publications Office CELLAR repository.
- Legacy Finlex and Swedish SFS addresses: rewritten to the current persistent forms.
- Web archive captures: error pages, frameset stubs, bodies under 256 bytes and "PDF"
  captures without the %PDF- signature are rejected.

Fetching goes through Sources (host allowlist, at least 1.1 s between requests to the same
host, robots.txt respected). Nothing here bypasses a challenge page.
"""

import re
from urllib.parse import unquote, urlparse

from .finlex.resolve import official_page
from .lineage import CELLAR, identity_strings, split_celex
from .sources import Page, Review, classify_error, norm, sha256_bytes

HUDOC_CONVERSION = (
    "https://hudoc.echr.coe.int/app/conversion/docx/html/body?library=ECHR&id={itemid}"
)
HUDOC_SHELL_BYTES = (14_000, 20_000)
HUDOC_MARKERS = (
    "THE FACTS", "EN FAIT", "PROCEDURE", "PROCÉDURE", "FOR THESE REASONS",
    "PAR CES MOTIFS", "JUDGMENT", "ARRÊT", "DECISION", "DÉCISION",
)
MIN_ARCHIVE_BYTES = 256
WAYBACK_ERRORS = (
    "Wayback Machine has not archived that URL",
    "This URL has been excluded from the Wayback Machine",
    "Got an HTTP 30",
    "Hrm.",
    "<frameset",
)
ELI_KIND = {"dir": "L", "reg": "R", "dec": "D", "reg_impl": "R", "reg_del": "R", "dir_impl": "L"}


def hudoc_itemid(url):
    text = unquote(url)
    m = re.search(r'"itemid"\s*:\s*\[\s*"(\d{3}-\d+)"', text) or re.search(
        r"[?&#](?:i|id|itemid)=(\d{3}-\d+)", text)
    return m[1] if m else None


def eurlex_celex(url):
    text = unquote(url)
    m = re.search(r"CELEX[:=](3\d{4}[LRD]\d{4})", text, re.I)
    if m:
        return m[1].upper()
    m = re.search(r"/eli/(dir|reg|dec|reg_impl|reg_del|dir_impl)/(\d{4})/(\d+)", text)
    if m:
        return f"3{m[2]}{ELI_KIND[m[1]]}{int(m[3]):04d}"
    return None


def finlex_legacy(url):
    p = urlparse(url)
    m = re.fullmatch(r"/(fi|sv)/laki/(alkup|ajantasa)/(\d{4})/(\d{4})(\d{4})([a-z]?)/?", p.path)
    if not m or p.hostname not in ("www.finlex.fi", "finlex.fi"):
        return None
    lang, kind, year, year2, number, suffix = m.groups()
    if year != year2:
        return None
    ident = f"{int(number)}{suffix}/{year}"
    form = "statute" if kind == "alkup" else "statute-consolidated"
    return official_page(ident, form=form, lang="fin" if lang == "fi" else "swe")


def sfs_legacy(url):
    text = unquote(url)
    host = urlparse(url).hostname or ""
    m = (re.search(r"[?&]bet=(\d{4}):(\d+)", text) if "rkrattsbaser" in host else None) or \
        re.search(r"sfs-(\d{4})-(\d+)", text) or \
        (re.search(r"lagen\.nu/(\d{4}):(\d+)", text) if "lagen.nu" in host else None)
    if not m:
        return None
    return f"https://data.riksdagen.se/dokument/sfs-{m[1]}-{m[2]}.html"


def classify(url):
    p = urlparse(url)
    host = p.hostname or ""
    if host == "hudoc.echr.coe.int":
        return "hudoc"
    if host == "eur-lex.europa.eu":
        return "eurlex"
    if host == "publications.europa.eu":
        return "cellar"
    if host in ("www.finlex.fi", "finlex.fi") and "/laki/" in p.path:
        return "finlex_legacy"
    if host in ("rkrattsbaser.gov.se", "lagen.nu") or (
            host.endswith("riksdagen.se") and "sfs-" in p.path and "data.riksdagen.se" != host):
        return "sfs_legacy"
    if host == "web.archive.org":
        return "archive"
    return "other"


def propose(url):
    """Offline: say what the link is and which persistent address should replace it."""
    kind = classify(url)
    out = {"input": url, "kind": kind, "proposed": None, "action": "NO_RULE"}
    if kind == "hudoc":
        itemid = hudoc_itemid(url)
        out["itemid"] = itemid
        if itemid:
            out["proposed"] = HUDOC_CONVERSION.format(itemid=itemid)
            out["action"] = "PROPOSED_UNVERIFIED"
            out["note"] = ("Keep the public HUDOC link for readers; verify the text through the "
                           "conversion endpoint, because the public page answers 200 with an "
                           "application shell for any item.")
        else:
            out["action"] = "REVIEW"
            out["note"] = "No HUDOC item id (for example 001-123456) found in the link."
    elif kind == "eurlex":
        celex = eurlex_celex(url)
        out["celex"] = celex
        if celex:
            out["proposed"] = CELLAR + celex
            out["action"] = "PROPOSED_UNVERIFIED"
        else:
            out["action"] = "REVIEW"
            out["note"] = "No CELEX number or ELI path found in the EUR-Lex link."
    elif kind == "cellar":
        out["action"] = "ALREADY_PERSISTENT"
    elif kind == "finlex_legacy":
        out["proposed"] = finlex_legacy(url)
        out["action"] = "PROPOSED_UNVERIFIED" if out["proposed"] else "REVIEW"
    elif kind == "sfs_legacy":
        out["proposed"] = sfs_legacy(url)
        out["action"] = "PROPOSED_UNVERIFIED" if out["proposed"] else "REVIEW"
    elif kind == "archive":
        out["action"] = "NEEDS_BODY_CHECK"
        out["note"] = "Archive captures are accepted only after the body check in heal()."
    return out


def is_hudoc_shell(body):
    """True when a HUDOC answer is the application shell rather than a judgment."""
    text = norm(Page(body).text)
    has_marker = any(m in text for m in HUDOC_MARKERS)
    lo, hi = HUDOC_SHELL_BYTES
    looks_like_app = b"<script" in body[:200_000].lower() and len(text) < 2_000
    return (not has_marker) and (looks_like_app or lo <= len(body) <= hi)


def archive_problems(body, *, expect_pdf=False):
    problems = []
    if len(body) < MIN_ARCHIVE_BYTES:
        problems.append(f"body is {len(body)} bytes (< {MIN_ARCHIVE_BYTES})")
    head = body[:4096].decode("utf-8", "replace")
    for marker in WAYBACK_ERRORS:
        if marker.lower() in head.lower():
            problems.append(f"archive error marker: {marker!r}")
    if expect_pdf and not body.startswith(b"%PDF-"):
        problems.append("PDF capture does not start with %PDF-")
    return problems


def heal(url, get=None):
    """Classify a link, propose a persistent address and, with get, check the bodies.

    get(url) -> (status, body). Use Sources.response through sources_get() for live checks.
    """
    out = propose(url)
    if get is None:
        return out
    checks = out.setdefault("checks", [])

    def probe(target):
        try:
            status, body = get(target)
        except (OSError, Review, ValueError) as exc:
            row = dict(url=target, **classify_error(exc))
            checks.append(row)
            return None, None
        checks.append({"url": target, "status": status, "bytes": len(body),
                       "sha256": sha256_bytes(body)})
        return status, body

    kind = out["kind"]
    if kind == "hudoc":
        status, body = probe(url)
        if body is not None and status == 200 and is_hudoc_shell(body):
            checks[-1]["finding"] = "false_200_application_shell"
        if out.get("proposed"):
            st2, body2 = probe(out["proposed"])
            if body2 is not None and st2 == 200 and any(
                    m in norm(Page(body2).text) for m in HUDOC_MARKERS):
                out["action"] = "VERIFIED"
            elif body2 is not None:
                out["action"] = "REVIEW"
                checks[-1]["finding"] = "conversion endpoint returned no judgment text"
            else:
                out["action"] = "UNVERIFIED"
    elif kind in ("eurlex", "cellar"):
        status, body = probe(url)
        if status == 202:
            checks[-1]["finding"] = "http_202_bot_challenge_not_a_document"
        target = out.get("proposed") or (url if kind == "cellar" else None)
        if target and target != url:
            st2, body2 = probe(target)
        else:
            st2, body2 = status, body
        if body2 is not None and st2 == 200 and len(body2) > 0:
            celex = out.get("celex") or url.rsplit("/", 1)[-1]
            try:
                ident = identity_strings(celex)
            except Review:
                ident = None
            folded = norm(Page(body2).text).replace("\u00a0", " ").casefold() if ident else ""
            ident_ok = bool(ident) and (
                ident["en"].casefold() in folded or ident["fr"].casefold() in folded
            )
            out["action"] = "VERIFIED" if ident_ok else "REVIEW"
            if not ident_ok:
                checks[-1]["finding"] = "act identity string not found in returned text"
        elif out["action"] != "REVIEW":
            out["action"] = "UNVERIFIED"
    elif kind in ("finlex_legacy", "sfs_legacy"):
        if out.get("proposed"):
            st2, body2 = probe(out["proposed"])
            out["action"] = "VERIFIED" if (body2 and st2 == 200) else "UNVERIFIED"
    elif kind == "archive":
        status, body = probe(url)
        if body is None:
            out["action"] = "UNVERIFIED"
        else:
            expect_pdf = url.lower().rstrip("/").endswith(".pdf")
            problems = archive_problems(body, expect_pdf=expect_pdf)
            if status != 200:
                problems.append(f"HTTP {status}")
            out["problems"] = problems
            out["action"] = "REJECTED" if problems else "VERIFIED"
    else:
        status, body = probe(url)
        out["action"] = "REACHABLE" if status == 200 and body else "UNVERIFIED"
    return out


def sources_get(sources):
    """Adapter: Sources -> get(url) -> (status, body), any HTTP status accepted."""

    def get(url):
        hdrs = None
        if urlparse(url).hostname == "publications.europa.eu":
            hdrs = {
                "Accept": "application/xhtml+xml, text/html;q=0.9",
                "Accept-Language": "en, eng;q=0.9, fr;q=0.8",
            }
        resp = sources.response(url, headers=hdrs, accept_status=None)
        return resp.status, resp.body

    return get


def hudoc_query_url(itemid):
    """Readable HUDOC address for citation lists (verification uses the conversion endpoint)."""
    require_id = re.fullmatch(r"\d{3}-\d+", itemid or "")
    if not require_id:
        raise Review(f"Not a HUDOC item id: {itemid!r}")
    return 'https://hudoc.echr.coe.int/eng#{"itemid":["' + itemid + '"]}'



EU_ACT = re.compile(r"\b(Directive|Regulation|Decision|Règlement|Décision)\s*\((?:EU|UE)\)\s*"
                    r"(?:No\s*|n[o°]\s*)?(\d{4})/(\d{1,4})\b", re.I)


def resolve_citation(text):
    """Turn a citation string or URL into persistent official addresses (offline).

    Returns every candidate the text supports; an empty list means the citation form is
    not recognised, not that the act does not exist.
    """
    text = str(text or "").strip()
    if re.match(r"https?://", text):
        p = propose(text)
        return {"input": text, "candidates": [c for c in [p.get("proposed")] if c],
                "kind": p["kind"], "action": p["action"]}
    found = []

    def add(kind, ident, url):
        if url not in [f["url"] for f in found]:
            found.append({"kind": kind, "id": ident, "url": url})

    for m in re.finditer(r"\b(3\d{4}[LRD]\d{4})\b", text):
        add("eu_celex", m[1], CELLAR + m[1])
    for m in EU_ACT.finditer(text):
        kind = {"d": "L", "r": "R"}.get(m[1][0].lower(), "D")
        if m[1].lower().startswith("déc") or m[1].lower().startswith("dec"):
            kind = "D"
        celex = f"3{m[2]}{kind}{int(m[3]):04d}"
        add("eu_celex", celex, CELLAR + celex)
    for m in re.finditer(r"\b(\d{3}-\d{5,7})\b", text):
        if re.search(r"hudoc|echr|cedh|itemid|application|requête", text, re.I):
            add("echr_hudoc", m[1], HUDOC_CONVERSION.format(itemid=m[1]))
    for m in re.finditer(r"\bSFS\s*(\d{4}):(\d+)\b", text):
        add("se_sfs", f"{m[1]}:{m[2]}", f"https://data.riksdagen.se/dokumentlista/?doktyp=sfs&"
            f"sok={m[1]}%3A{m[2]}&utformat=json")
    for m in re.finditer(r"\b(LOV|FOR)-(\d{4}-\d{2}-\d{2}-\d+)\b", text):
        kind = "lov" if m[1] == "LOV" else "forskrift"
        add("no_lovdata", f"{m[1]}-{m[2]}", f"https://lovdata.no/dokument/LTI/{kind}/{m[2]}")
    if re.search(r"finlex|\blaki\b|\blag\b|\basetus\b|\bförordning\b|\bFI\b", text, re.I):
        taken = [mm.span() for mm in EU_ACT.finditer(text)]
        for m in re.finditer(r"\b(\d{1,4})/(\d{4})\b", text):
            if any(a <= m.start() < b for a, b in taken):
                continue
            ident = f"{m[1]}/{m[2]}"
            add("fi_finlex", ident, official_page(ident, form="statute"))
    m = re.search(r"\b(?:lov|act)\s*(?:nr\.?|no\.?)?\s*(\d{1,4})\s*(?:af|of)\s*"
                  r"(\d{1,2})[./ ](\d{1,2})[./ ](\d{4})", text, re.I)
    if m and re.search(r"\b(DK|Danish|dansk|lov nr)\b", text, re.I):
        add("dk_retsinformation", f"{m[1]}/{m[4]}",
            f"https://www.retsinformation.dk/eli/lta/{m[4]}/{m[1]}")
    return {"input": text, "candidates": found,
            "action": "RESOLVED" if found else "NOT_RECOGNISED"}
