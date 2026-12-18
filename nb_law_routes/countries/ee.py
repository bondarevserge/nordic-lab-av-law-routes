"""Estonia (EE) audiovisual law adapter.

Wires riigikogu.ee, riigiteataja.ee, ttja.ee and adr.rik.ee.
Seed checks:
- RT I Gazette entries & Ministry of Culture accessibility regulations.
- TTJA subtitling / accessibility quota decisions (EE-03 / EE-04) with strict
  abstention when period, threshold, observed share, or exemption status is missing.
"""

import re
from datetime import date

from nb_law_routes.countries.base import (
    classify_stage,
    fingerprint_passages,
    validate_stage,
    verify_fingerprints,
)
from nb_law_routes.sources import norm, require

RT_ID_RE = re.compile(r"^[0-9A-Za-z._-]{3,64}$")


def riigiteataja_url(rt_id):
    text = str(rt_id).strip()
    require(RT_ID_RE.fullmatch(text), f"Invalid Riigi Teataja identifier {rt_id!r}")
    return f"https://www.riigiteataja.ee/akt/{text}"


def ttja_url(path=""):
    return f"https://ttja.ee/{str(path).lstrip('/')}"


def riigikogu_url(path=""):
    return f"https://www.riigikogu.ee/{str(path).lstrip('/')}"


def adr_url(path=""):
    return f"https://adr.rik.ee/{str(path).lstrip('/')}"


def resolve(*, rt_id=None, ttja_path="", riigikogu_path="", adr_path=""):
    """Build explicit official Estonian primary-source URLs."""
    urls = {
        "ttja": ttja_url(ttja_path),
        "riigikogu": riigikogu_url(riigikogu_path),
        "adr": adr_url(adr_path),
    }
    if rt_id is not None:
        urls["riigiteataja"] = riigiteataja_url(rt_id)
    return {"country": "EE", "urls": urls}


def read(record):
    """Validate an Estonian RT I / TTJA quota-decision record (EE-03 / EE-04 schema)."""
    require(isinstance(record, dict), "Expected a dictionary for Estonian record")
    for key in ("id", "title", "authority", "rt_i_ref", "legal_stage", "source_url"):
        require(
            isinstance(record.get(key), str) and record[key].strip(),
            f"Missing required Estonian schema field {key!r}",
        )
    validate_stage(record["legal_stage"])
    url = record["source_url"].strip()
    require(
        url.startswith("https://")
        and any(
            host in url
            for host in ("riigiteataja.ee", "ttja.ee", "riigikogu.ee", "adr.rik.ee")
        ),
        "Estonian source_url must point to an official EE host (riigiteataja.ee/ttja.ee/riigikogu.ee/adr.rik.ee)",
    )
    return dict(record)


def check_quota_decision(record, *, as_of):
    """Evaluate a TTJA subtitling/accessibility quota decision with strict abstention."""
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    rec = read(record)
    stage = classify_stage(
        declared_stage=rec["legal_stage"],
        as_of=as_of,
        commencement=rec.get("commencement_date"),
        repealed_on=rec.get("repealed_date"),
    )

    confirm = []
    if not stage["is_in_force"]:
        confirm.append(
            f"Legal basis {rec['rt_i_ref']} is at stage {stage['effective_stage']!r}, not in force on {as_of.isoformat()}."
        )

    for field, prompt in (
        ("period_start", "Confirm the start date of the quota reporting period."),
        ("period_end", "Confirm the end date of the quota reporting period."),
        ("decision_date", "Confirm the signed TTJA decision date."),
        ("required_share_pct", "Confirm the statutory required accessibility/subtitling share (%)."),
        ("observed_share_pct", "Confirm the verified observed share (%) from the TTJA record."),
    ):
        if rec.get(field) is None:
            confirm.append(prompt)

    exemption = rec.get("exemption_status", "unknown")
    require(
        exemption in ("none", "granted", "unknown"),
        f"Invalid exemption_status {exemption!r}; use none, granted, or unknown",
    )
    if exemption == "unknown":
        confirm.append("Confirm whether TTJA granted an exemption or derogation.")

    if rec.get("period_start") and rec.get("period_end"):
        p_start = date.fromisoformat(rec["period_start"])
        p_end = date.fromisoformat(rec["period_end"])
        require(p_start <= p_end, "period_start cannot be later than period_end")

    if confirm:
        return {
            "country": "EE",
            "id": rec["id"],
            "rt_i_ref": rec["rt_i_ref"],
            "as_of": as_of.isoformat(),
            "action": "UNRESOLVED" if stage["is_in_force"] else stage["action"],
            "stage": stage,
            "compliance_status": None,
            "gap_pct_points": None,
            "confirm": confirm,
            "source_url": rec["source_url"],
        }

    req_pct = float(rec["required_share_pct"])
    obs_pct = float(rec["observed_share_pct"])
    require(0.0 <= req_pct <= 100.0 and 0.0 <= obs_pct <= 100.0, "Quota percentages must be 0..100")
    gap = round(obs_pct - req_pct, 2)
    if exemption == "granted":
        compliance = "exempted_by_decision"
    elif obs_pct >= req_pct:
        compliance = "met"
    else:
        compliance = "shortfall"

    return {
        "country": "EE",
        "id": rec["id"],
        "rt_i_ref": rec["rt_i_ref"],
        "as_of": as_of.isoformat(),
        "action": "REVIEW" if compliance == "shortfall" else "RECHECK_CURRENT_TEXT",
        "stage": stage,
        "required_share_pct": req_pct,
        "observed_share_pct": obs_pct,
        "gap_pct_points": gap,
        "exemption_status": exemption,
        "compliance_status": compliance,
        "decision_date": rec["decision_date"],
        "period": [rec["period_start"], rec["period_end"]],
        "source_url": rec["source_url"],
    }


def check(record, *, as_of):
    return check_quota_decision(record, as_of=as_of)


def compare(before_record, after_record, *, as_of):
    """Compare two Estonian quota decisions without silently treating missing shares as zero."""
    first = check_quota_decision(before_record, as_of=as_of)
    second = check_quota_decision(after_record, as_of=as_of)
    statuses = [first["compliance_status"], second["compliance_status"]]
    state = "unresolved" if None in statuses else ("same" if statuses[0] == statuses[1] else "changed")
    out = {
        "country": "EE",
        "as_of": as_of.isoformat() if isinstance(as_of, date) else str(as_of),
        "state": state,
        "statuses": statuses,
        "before": first,
        "after": second,
    }
    if state != "unresolved":
        out["observed_delta_pct_points"] = round(
            second["observed_share_pct"] - first["observed_share_pct"], 2
        )
    return out


def fingerprints(passages, expected=None):
    if expected is None:
        return fingerprint_passages(passages)
    return verify_fingerprints(passages, expected)


def parse_statute_snapshot(raw_text_or_xml, *, expected_sha256=None, source_url=None,
                           retrieved_on=None):
    """Tier 2: verify a saved official export by SHA-256 and split it into numbered units."""
    from nb_law_routes.countries.base import parse_statute_snapshot as _parse

    return _parse(raw_text_or_xml, country="EE", expected_sha256=expected_sha256,
                  source_url=source_url, retrieved_on=retrieved_on)
