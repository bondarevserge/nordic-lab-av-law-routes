"""Shared contracts for Nordic-Baltic legal-stage typing and country adapters.

Never conflate enactment with commencement or announcement with payment.
"""

from datetime import date

from nb_law_routes.sources import Review, digest, norm, require

LEGAL_STAGES = (
    "draft",
    "tabled",
    "adopted",
    "assented",
    "published",
    "in-force",
    "repealed",
)

STAGE_RANK = {stage: idx for idx, stage in enumerate(LEGAL_STAGES)}

PAYMENT_STAGES = (
    "announced",
    "allocated",
    "contracted",
    "disbursed",
    "paid",
)

PAYMENT_RANK = {stage: idx for idx, stage in enumerate(PAYMENT_STAGES)}


def validate_stage(stage):
    require(stage in STAGE_RANK, f"Unsupported legal stage {stage!r}; expected one of {LEGAL_STAGES}")
    return stage


def validate_payment_stage(stage):
    require(
        stage in PAYMENT_RANK,
        f"Unsupported payment stage {stage!r}; expected one of {PAYMENT_STAGES}",
    )
    return stage


def classify_stage(*, declared_stage, as_of=None, commencement=None, repealed_on=None):
    """Evaluate effective legal stage without conflating adoption/publication with commencement."""
    validate_stage(declared_stage)
    if as_of is None:
        return {
            "declared_stage": declared_stage,
            "effective_stage": declared_stage,
            "is_in_force": declared_stage == "in-force",
            "action": "RECHECK_CURRENT_TEXT" if declared_stage == "in-force" else "WATCH",
        }
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    if isinstance(commencement, str):
        commencement = date.fromisoformat(commencement)
    if isinstance(repealed_on, str):
        repealed_on = date.fromisoformat(repealed_on)

    if repealed_on is not None and as_of >= repealed_on:
        return {
            "declared_stage": declared_stage,
            "effective_stage": "repealed",
            "as_of": as_of.isoformat(),
            "is_in_force": False,
            "action": "REVIEW",
            "note": "Instrument reached its repeal date on or before as_of.",
        }

    if declared_stage in ("draft", "tabled", "adopted", "assented"):
        return {
            "declared_stage": declared_stage,
            "effective_stage": declared_stage,
            "as_of": as_of.isoformat(),
            "is_in_force": False,
            "action": "WATCH",
            "note": "Pre-publication legislative stage; cannot be treated as in-force law.",
        }

    if declared_stage == "repealed":
        return {
            "declared_stage": "repealed",
            "effective_stage": "repealed",
            "as_of": as_of.isoformat(),
            "is_in_force": False,
            "action": "REVIEW",
            "note": "Instrument is repealed.",
        }

    if commencement is not None and as_of < commencement:
        return {
            "declared_stage": declared_stage,
            "effective_stage": "published",
            "as_of": as_of.isoformat(),
            "commencement": commencement.isoformat(),
            "is_in_force": False,
            "action": "WATCH",
            "note": "Published instrument has not yet reached its commencement date.",
        }

    if declared_stage == "published" and commencement is None:
        return {
            "declared_stage": "published",
            "effective_stage": "published",
            "as_of": as_of.isoformat(),
            "is_in_force": False,
            "action": "REVIEW",
            "note": "Published text without verified commencement date cannot be assumed in force.",
        }

    return {
        "declared_stage": declared_stage,
        "effective_stage": "in-force",
        "as_of": as_of.isoformat(),
        "commencement": commencement.isoformat() if commencement else None,
        "is_in_force": True,
        "action": "RECHECK_CURRENT_TEXT",
        "note": "Commencement reached; verify subsequent amendments against current official text.",
    }


def classify_payment_stage(stage):
    """Prevent conflation of funding announcements or allocations with actual disbursement/payment."""
    validate_payment_stage(stage)
    paid = stage in ("disbursed", "paid")
    return {
        "payment_stage": stage,
        "counts_as_paid": paid,
        "note": (
            "Disbursement or payment evidenced."
            if paid
            else "Pre-payment funding stage; do not report as disbursed or paid."
        ),
    }


def fingerprint_passages(passages):
    """Compute deterministic SHA-256 digests for normalized passage mappings."""
    require(isinstance(passages, dict) and passages, "Expected a non-empty passage mapping")
    return {label: digest(norm(text)) for label, text in sorted(passages.items())}


def verify_fingerprints(passages, expected):
    """Verify normalized passages against pinned digests without silent refresh."""
    actual = fingerprint_passages(passages)
    mismatches = {}
    for label, want in expected.items():
        got = actual.get(label)
        if got != want:
            mismatches[label] = {"expected": want, "actual": got}
    if mismatches:
        raise Review(f"Fingerprint mismatch for {', '.join(sorted(mismatches))}")
    return {"action": "MATCH", "checked": len(expected), "fingerprints": actual}


# ---------------------------------------------------------------------------
# Tier 2: verification of saved official exports (e-TAR, Riigi Teataja)
# ---------------------------------------------------------------------------

import re  # noqa: E402
from hashlib import sha256 as _sha256  # noqa: E402
from xml.etree import ElementTree as _ET  # noqa: E402

UNIT_PATTERNS = {
    "LT": re.compile(r"(?<![0-9])([1-9][0-9]{0,3}(?:-[0-9]{1,2})?)\s+straipsnis\.\s*"),
    "EE": re.compile(r"§\s*([1-9][0-9]{0,3}(?:\^?[0-9]{1,2})?)\.\s*"),
}


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _xml_units(root, country):
    """AKN <article>/<section> with <num>, or Riigi Teataja <paragrahv>/<paragrahvNr>."""
    units = []
    for el in root.iter():
        name = _local(el.tag)
        number = None
        if name in ("article", "section"):
            num = next((c for c in el if _local(c.tag) == "num"), None)
            number = norm("".join(num.itertext())) if num is not None else el.get("eId")
        elif name == "paragrahv":
            num = next((c for c in el if _local(c.tag) == "paragrahvNr"), None)
            number = norm("".join(num.itertext())) if num is not None else None
        if number:
            text = norm(" ".join(el.itertext()))
            units.append({"number": re.sub(r"[^0-9A-Za-z^-]", "", number) or number,
                          "text": text, "sha256": digest(text)})
    return units


def _title_from_xml(root):
    for el in root.iter():
        if _local(el.tag) in ("docTitle", "pealkiri", "title", "aktinimi"):
            t = norm(" ".join(el.itertext()))
            if t:
                return t
    return None


def parse_statute_snapshot(raw_text_or_xml, *, country, expected_sha256=None, source_url=None,
                           retrieved_on=None):
    """Verify a saved official statute export byte-for-byte, then split it into units.

    Tier 2 (Lithuania e-TAR, Estonia Riigi Teataja): the export is saved by a person from
    the official portal. The tool never bypasses a WAF or CAPTCHA to fetch it.
    """
    require(country in UNIT_PATTERNS, f"Snapshot parsing is defined for {sorted(UNIT_PATTERNS)}")
    raw = raw_text_or_xml.encode("utf-8") if isinstance(raw_text_or_xml, str) else raw_text_or_xml
    require(isinstance(raw, bytes) and raw.strip(), "Empty snapshot")
    actual = _sha256(raw).hexdigest()
    hash_state = "not_pinned"
    if expected_sha256 is not None:
        require(re.fullmatch(r"[0-9a-f]{64}", str(expected_sha256).lower()),
                "expected_sha256 must be 64 hex characters")
        require(actual == expected_sha256.lower(),
                f"Snapshot SHA-256 {actual} differs from the pinned value. Re-export and review.")
        hash_state = "match"
    head = raw.lstrip()[:200].lower()
    title, units, fmt = None, [], "text"
    if head.startswith(b"<?xml") or head.startswith(b"<akomantoso") or head.startswith(b"<oigusakt"):
        require(b"<!doctype" not in raw.lower() and b"<!entity" not in raw.lower(),
                "Unexpected XML declaration")
        root = _ET.fromstring(raw)
        fmt = "akn" if _local(root.tag) == "akomaNtoso" else "xml"
        title = _title_from_xml(root)
        units = _xml_units(root, country)
        text = norm(" ".join(root.itertext()))
    else:
        if b"<html" in head or b"<!doctype html" in head or b"<body" in raw[:4000].lower():
            from nb_law_routes.sources import Page

            fmt, text = "html", Page(raw).text
            m = re.search(rb"<title[^>]*>(.*?)</title>", raw, re.S | re.I)
            title = norm(m[1].decode("utf-8", "replace")) if m else None
        else:
            text = norm(raw.decode("utf-8", "replace"))
        marks = list(UNIT_PATTERNS[country].finditer(text))
        for i, m in enumerate(marks):
            end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
            body = norm(text[m.end():end])
            units.append({"number": m[1], "text": body, "sha256": digest(body)})
    numbers = [u["number"] for u in units]
    dupes = sorted({n for n in numbers if numbers.count(n) > 1})
    problems = []
    if not units:
        problems.append("No numbered units found")
    if dupes:
        problems.append(f"Duplicate unit numbers {dupes}: export may mix versions")
    if hash_state == "not_pinned":
        problems.append("No pinned SHA-256: record this hash with the export date before relying on it")
    return {
        "country": country,
        "tier": 2,
        "format": fmt,
        "title": title,
        "source_url": source_url,
        "retrieved_on": retrieved_on,
        "snapshot_sha256": actual,
        "hash_state": hash_state,
        "text_sha256": digest(text),
        "units": units,
        "unit_count": len(units),
        "action": "VERIFIED_SNAPSHOT" if not problems else "REVIEW",
        "problems": problems,
        "note": "Snapshot verification proves the saved bytes are unchanged, not that the export "
        "is the current consolidated version. Recheck the portal's version date.",
    }
