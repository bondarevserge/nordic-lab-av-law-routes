"""Sweden (SE) audiovisual law adapter.

Wires riksdagen.se, svenskforfattningssamling.se and mediemyndigheten.se.
Seed checks:
- SFS 2026:1903 (YGL 1991:1469 Ch. 3 § 2 2nd para pt. 3 + EU-membership condition)
  vs. SFS 2010:696 (Radio and Television Act Ch. 9 §§ 1-2, 4 public-service must-carry cap).
- SFS 2026:2107 (amendment to Förordning 2022:1386, production incentive handover).
"""

import re
from datetime import date
from urllib.parse import quote

from nb_law_routes.countries.base import (
    classify_payment_stage,
    classify_stage,
    fingerprint_passages,
    verify_fingerprints,
)
from nb_law_routes.sources import Page, norm, require

SFS_RE = re.compile(r"^([12][0-9]{3}):([1-9][0-9]{0,4})$")

SEED_INSTRUMENTS = {
    "SFS 2026:1903": {
        "sfs": "2026:1903",
        "amends": "1991:1469",
        "title": "Lag om ändring i yttrandefrihetsgrundlagen (YGL Ch. 3 § 2)",
        "declared_stage": "published",
        "commencement": "2027-01-01",
        "level": "constitutional",
        "issued": "2026-11-19",
        "gazette_published": "2026-11-24",
        "preparatory_works": "Prop. 2025/26:59, bet. 2025/26:KU32, rskr. 2025/26:213, "
        "bet. 2026/27:KU7, rskr. 2026/27:12",
        "read": "SFS 2026:1903 PDF ('Utfärdad den 19 november 2026'; 'Denna lag träder i kraft "
        "den 1 januari 2027'), svenskforfattningssamling.se record (published 2026-11-24) and the "
        "Government Offices change register for 1991:1469, read 2026-12-18",
    },
    "SFS 2010:696": {
        "sfs": "2010:696",
        "amends": None,
        "title": "Radio- och tv-lag (Ch. 9 §§ 1-2 must-carry cap)",
        "declared_stage": "in-force",
        "commencement": "2010-08-01",
        "level": "statutory",
    },
    "SFS 2026:2107": {
        "sfs": "2026:2107",
        "amends": "2022:1386",
        "title": "Förordning om ändring i förordningen (2022:1386) om statligt stöd till produktion av audiovisuella verk",
        "declared_stage": "published",
        "commencement": "2027-01-01",
        "level": "ordinance",
    },
}


def split_sfs(sfs_id):
    cleaned = norm(str(sfs_id)).removeprefix("SFS ").strip()
    m = SFS_RE.fullmatch(cleaned)
    require(m, f"Expected Swedish SFS identifier YYYY:NNN, got {sfs_id!r}")
    return m[1], m[2]


# Month folder of the official PDF in Svensk författningssamling. It is not derivable
# from the SFS number, so only instruments with a known folder get a PDF URL.
GAZETTE_MONTH = {"2026:1903": "2026-11"}
PROP_2025_26_59 = (
    "https://www.riksdagen.se/sv/dokument-och-lagar/dokument/proposition/"
    "tillganglighetskrav-for-vissa-medier_hd0359/html/"
)


def sfs_gazette_url(sfs_id, month=None):
    """Official PDF in Svensk författningssamling (www.svenskforfattningssamling.se)."""
    year, num = split_sfs(sfs_id)
    month = month or GAZETTE_MONTH.get(f"{year}:{num}")
    if not month:
        return None
    require(re.fullmatch(r"[12][0-9]{3}-[01][0-9]", month), "Month folder must be YYYY-MM")
    return (
        f"https://www.svenskforfattningssamling.se/sites/default/files/sfs/{month}/"
        f"SFS{year}-{num}.pdf"
    )


def riksdagen_sfs_url(sfs_id):
    """Consolidated text at data.riksdagen.se. Amending acts live inside their base act."""
    year, num = split_sfs(sfs_id)
    return f"https://data.riksdagen.se/dokument/sfs-{year}-{num}.html"


def riksdagen_search_url(sfs_id):
    year, num = split_sfs(sfs_id)
    return (
        "https://data.riksdagen.se/dokumentlista/?doktyp=sfs&sok="
        + quote(f"{year}:{num}", safe="")
        + "&utformat=json"
    )


def mediemyndigheten_url(path=""):
    clean = str(path).lstrip("/")
    return f"https://mediemyndigheten.se/{clean}"


def resolve(sfs_id):
    """Return canonical official Swedish source URLs for an SFS instrument."""
    year, num = split_sfs(sfs_id)
    canonical = f"{year}:{num}"
    seed = SEED_INSTRUMENTS.get(f"SFS {canonical}", {})
    amends = seed.get("amends")
    urls = {
        "riksdagen_search": riksdagen_search_url(canonical),
        "regulator": mediemyndigheten_url(),
    }
    gazette = sfs_gazette_url(canonical)
    if gazette:
        urls["gazette_pdf"] = gazette
    if amends:
        urls["riksdagen_consolidated_base"] = riksdagen_sfs_url(amends)
    else:
        urls["riksdagen_consolidated"] = riksdagen_sfs_url(canonical)
    if canonical == "2026:1903":
        urls["government_bill"] = PROP_2025_26_59
    return {
        "country": "SE",
        "instrument": f"SFS {canonical}",
        "urls": urls,
        "meta": seed or None,
        "note": None if gazette else "PDF month folder unknown: find the PDF via the "
        "Svensk författningssamling search page; the URL is not guessed.",
    }


def read(raw, *, is_html=False):
    """Normalize raw Swedish HTML or text into clean UTF-8 text."""
    if isinstance(raw, bytes):
        if is_html:
            return Page(raw).text
        return norm(raw.decode("utf-8"))
    require(isinstance(raw, str) and raw.strip(), "Empty Swedish source text")
    if is_html:
        return Page(raw.encode("utf-8")).text
    return norm(raw)


def check_must_carry(ygl_text, rtvl_text, *, as_of):
    """Compare SFS 2026:1903 (YGL Ch. 3 § 2) against SFS 2010:696 (Ch. 9 §§ 1-2)."""
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    ygl = read(ygl_text)
    rtvl = read(rtvl_text)

    ygl_markers = {
        "sfs_2026_1903": "2026:1903" in ygl,
        "ch3_sec2": "3 kap." in ygl and "2 §" in ygl,
        "eu_membership_condition": (
            "medlemskapet i Europeiska unionen" in ygl or "Europeiska unionen" in ygl
        ),
        "point_3_transmission": "3." in ygl,
    }
    rtvl_markers = {
        "sfs_2010_696": "2010:696" in rtvl,
        "ch9_sec1_or_2": "9 kap." in rtvl and ("1 §" in rtvl or "2 §" in rtvl),
        "four_channel_public_service_cap": (
            "högst fyra" in rtvl.casefold()
            or "fyra tv-program" in rtvl.casefold()
            or "inte fler än fyra" in rtvl.casefold()
        ),
    }

    ygl_stage = classify_stage(
        declared_stage="published",
        as_of=as_of,
        commencement=date(2027, 1, 1),
    )
    rtvl_stage = classify_stage(
        declared_stage="in-force",
        as_of=as_of,
        commencement=date(2010, 8, 1),
    )
    all_present = all(ygl_markers.values()) and all(rtvl_markers.values())
    action = ygl_stage["action"] if all_present else "REVIEW"
    return {
        "country": "SE",
        "check": "se-must-carry-ygl-vs-rtvl",
        "as_of": as_of.isoformat(),
        "action": action,
        "constitutional_instrument": {
            "id": "SFS 2026:1903",
            "amends": "YGL (1991:1469) Ch. 3 § 2 2nd para pt. 3",
            "stage": ygl_stage,
            "markers": ygl_markers,
            "urls": resolve("2026:1903")["urls"],
        },
        "statutory_instrument": {
            "id": "SFS 2010:696",
            "provisions": "Ch. 9 §§ 1-2 (4 public-service must-carry cap)",
            "stage": rtvl_stage,
            "markers": rtvl_markers,
            "urls": resolve("2010:696")["urls"],
        },
        "layer_separation_warning": (
            "YGL Ch. 3 § 2 sets constitutional enabling bounds (with EU-membership condition "
            "from 2027-01-01); the operational 4-channel must-carry cap sits in SFS 2010:696 Ch. 9 §§ 1-2."
        ),
        "fingerprints": fingerprint_passages({"ygl": ygl, "rtvl": rtvl}),
    }


def check_incentive_handover(text, *, as_of, payment_stage="announced"):
    """Verify SFS 2026:2107 production incentive handover without conflating enactment and payment."""
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    body = read(text)
    markers = {
        "sfs_2026_2107": "2026:2107" in body,
        "base_ordinance_2022_1386": "2022:1386" in body,
        "commencement_2027_01_01": (
            "2027-01-01" in body or "1 januari 2027" in body.casefold()
        ),
    }
    stage = classify_stage(
        declared_stage="published",
        as_of=as_of,
        commencement=date(2027, 1, 1),
    )
    payment = classify_payment_stage(payment_stage)
    action = stage["action"] if all(markers.values()) else "REVIEW"
    return {
        "country": "SE",
        "check": "se-incentive-handover-2026-2107",
        "as_of": as_of.isoformat(),
        "action": action,
        "instrument": "SFS 2026:2107",
        "amends": "Förordning (2022:1386)",
        "stage": stage,
        "payment": payment,
        "markers": markers,
        "urls": resolve("2026:2107")["urls"],
        "fingerprints": fingerprint_passages({"ordinance": body}),
    }


def check(kind, *, as_of, **kwargs):
    """Unified entry point matching country adapter contract."""
    if kind == "must_carry":
        return check_must_carry(kwargs["ygl_text"], kwargs["rtvl_text"], as_of=as_of)
    if kind == "incentive_handover":
        return check_incentive_handover(
            kwargs["text"],
            as_of=as_of,
            payment_stage=kwargs.get("payment_stage", "announced"),
        )
    raise ValueError(f"Unknown Swedish check kind {kind!r}")


def compare(before_passages, after_passages):
    """Compare two normalized Swedish statutory passage maps and report changed keys."""
    fp_before = fingerprint_passages(before_passages)
    fp_after = fingerprint_passages(after_passages)
    keys = sorted(set(fp_before) | set(fp_after))
    changed = [k for k in keys if fp_before.get(k) != fp_after.get(k)]
    return {
        "country": "SE",
        "action": "REVIEW" if changed else "MATCH",
        "changed_keys": changed,
        "before_fingerprints": fp_before,
        "after_fingerprints": fp_after,
    }


def fingerprints(passages, expected=None):
    """Return digests or verify against pinned digests without silent refresh."""
    if expected is None:
        return fingerprint_passages(passages)
    return verify_fingerprints(passages, expected)


# ---------------------------------------------------------------------------
# Live Riksdagen parsers (data.riksdagen.se) and the SFS 2026:1903 route
# ---------------------------------------------------------------------------

import json  # noqa: E402
from html.parser import HTMLParser  # noqa: E402

from nb_law_routes.sources import digest, sha256_bytes  # noqa: E402


def parse_dokumentlista(raw, sfs_id):
    """Find the consolidated base act that the Riksdagen list says includes an amendment."""
    data = json.loads(raw)
    lista = data.get("dokumentlista") or {}
    docs = lista.get("dokument") or []
    if isinstance(docs, dict):
        docs = [docs]
    target = "SFS " + ":".join(split_sfs(sfs_id))
    hits = []
    for d in docs:
        status = norm(" ".join(str(x) for x in (
            d.get("undertitel") or "",
            (d.get("sokdata") or {}).get("statusrad") or "",
        )))
        if f"t.o.m. {target}" in status:
            hits.append({
                "dok_id": d.get("dok_id") or d.get("id"),
                "beteckning": d.get("beteckning"),
                "titel": norm(str(d.get("titel") or "")),
                "status": status,
                "published": d.get("publicerad"),
            })
    require(len(hits) == 1, f"Expected one consolidated act amended t.o.m. {target}, got {len(hits)}")
    return hits[0]


class _SfsHtml(HTMLParser):
    """Split a Riksdagen SFS page into chapter/section units by <a name="K3P2"> anchors."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.units, self.current, self.preamble, self.hide = {}, None, [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hide += 1
        if tag == "a":
            name = dict(attrs).get("name") or dict(attrs).get("id") or ""
            m = re.fullmatch(r"K(\d+[a-z]?)P(\d+[a-z]?)", name)
            if m:
                self.current = (m[1], m[2])
                self.units.setdefault(self.current, [])
            elif re.fullmatch(r"K\d+[a-z]?", name):
                self.current = None

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.hide:
            self.hide -= 1

    def handle_data(self, data):
        if self.hide:
            return
        (self.units[self.current] if self.current else self.preamble).append(data)


def parse_sfs_html(raw):
    p = _SfsHtml()
    p.feed(raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw)
    p.close()
    pre = norm(" ".join(p.preamble))
    m = re.search(r"Ändrad\s*:?\s*t\.o\.m\.\s*SFS\s*(\d{4}:\d+)", pre) or re.search(
        r"Ändrad\s*:?\s*t\.o\.m\.\s*SFS\s*(\d{4}:\d+)",
        norm(" ".join(" ".join(v) for v in p.units.values())),
    )
    units = {f"{c}:{s}": norm(" ".join(v)) for (c, s), v in p.units.items()}
    return {"amended_up_to": m[1] if m else None, "units": units, "preamble": pre[:2000]}


def check_sfs_2026_1903(*, listing, ygl_html, rtvl_html, pdf=None, prop_html=None, as_of):
    """Constitutional enabling rule (YGL 3:2, SFS 2026:1903) vs the ordinary must-carry
    duty (RTVL 2010:696 ch. 9 §§ 1-2). Offline over raw bytes; live via check_live()."""
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    problems = []
    base = parse_dokumentlista(listing, "2026:1903")
    if base["beteckning"] != "1991:1469":
        problems.append(f"Riksdagen lists {base['beteckning']!r}, not YGL 1991:1469")
    ygl = parse_sfs_html(ygl_html)
    if ygl["amended_up_to"] != "2026:1903":
        problems.append(f"YGL consolidated text is amended up to {ygl['amended_up_to']!r}")
    y32 = ygl["units"].get("3:2", "")
    access = all(w in y32 for w in ("textning", "tolkning", "uppläst text"))
    if not access:
        problems.append("YGL 3 kap. 2 § does not show the accessibility-services wording")
    rtvl = parse_sfs_html(rtvl_html)
    ch9 = " ".join(rtvl["units"].get(k, "") for k in ("9:1", "9:2"))
    four = bool(re.search(r"\bhögst fyra\b|\bfyra\b", ch9))
    if not ch9:
        problems.append("RTVL 9 kap. 1-2 §§ not found")
    elif not four:
        problems.append("RTVL 9 kap. 1-2 §§ do not show a four-programme cap")
    pdf_info = None
    if pdf is not None:
        pdf_info = {"is_pdf": pdf[:5] == b"%PDF-", "bytes": len(pdf), "sha256": sha256_bytes(pdf)}
        if not pdf_info["is_pdf"]:
            problems.append("SFS 2026:1903 gazette response is not a PDF")
    prop_info = None
    if prop_html is not None:
        text = Page(prop_html).text
        prop_info = {s: bool(re.search(rf"(?<![0-9.]){re.escape(s)}\s+[A-ZÅÄÖ]", text))
                     for s in ("6.5", "9.2")}
        if not all(prop_info.values()):
            problems.append("Prop. 2025/26:59 sections 6.5 / 9.2 not both found")
    ygl_stage = classify_stage(declared_stage="published", as_of=as_of,
                               commencement=date.fromisoformat(
                                   SEED_INSTRUMENTS["SFS 2026:1903"]["commencement"]))
    return {
        "country": "SE",
        "check": "se-2026-1903",
        "as_of": as_of.isoformat(),
        "action": "REVIEW" if problems else ygl_stage["action"],
        "problems": problems,
        "riksdagen_listing": base,
        "constitutional_layer": {
            "instrument": "SFS 2026:1903 amending YGL (1991:1469) 3 kap. 2 §",
            "nature": "Enabling (delegation) rule: permits ordinary law to require network "
            "operators to carry accessibility services. It imposes no duty by itself.",
            "accessibility_wording_found": access,
            "section_sha256": digest(y32) if y32 else None,
            "stage": ygl_stage,
            "commencement_source": (
                "SFS 2026:1903 PDF ('Denna lag träder i kraft den 1 januari 2027'), "
                "verified live 2026-12-18"
            ),
        },
        "statutory_layer": {
            "instrument": "Radio- och tv-lag (2010:696) 9 kap. 1-2 §§",
            "nature": "Ordinary statute: the operative must-carry duty and its cap.",
            "four_programme_cap_found": four,
            "amended_up_to": rtvl["amended_up_to"],
            "sections_sha256": digest(ch9) if ch9 else None,
        },
        "gazette_pdf": pdf_info,
        "government_bill_sections": prop_info,
        "urls": resolve("2026:1903")["urls"],
        "trap": "Do not report the YGL amendment as a direct obligation on cable operators.",
    }


def check_live(fetch, as_of):
    urls = resolve("2026:1903")["urls"]
    return check_sfs_2026_1903(
        listing=fetch(urls["riksdagen_search"]),
        ygl_html=fetch(riksdagen_sfs_url("1991:1469")),
        rtvl_html=fetch(riksdagen_sfs_url("2010:696")),
        pdf=fetch(urls["gazette_pdf"]),
        prop_html=fetch(PROP_2025_26_59),
        as_of=as_of,
    )
