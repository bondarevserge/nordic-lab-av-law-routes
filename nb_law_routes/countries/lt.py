"""Lithuania (LT) audiovisual law adapter.

Wires e-seimas.lrs.lt, e-tar.lt, rtk.lt and lkc.lt.
Seed checks:
- LRTK decisions and licensing records (LT-G01).
- LKC allocation snapshot diff separating allocation-replacement from true addition
  (preventing double-counting) and separating allocation announcements from payments.
"""

import re
from datetime import date

from nb_law_routes.countries.base import (
    classify_payment_stage,
    classify_stage,
    fingerprint_passages,
    validate_payment_stage,
    validate_stage,
    verify_fingerprints,
)
from nb_law_routes.sources import norm, require

TAR_ID_RE = re.compile(r"^[A-Za-z0-9._-]{4,80}$")


def etar_url(tar_id):
    text = str(tar_id).strip()
    require(TAR_ID_RE.fullmatch(text), f"Invalid e-tar.lt identifier {tar_id!r}")
    return f"https://www.e-tar.lt/portal/lt/legalAct/{text}"


def eseimas_url(doc_id):
    text = str(doc_id).strip()
    require(TAR_ID_RE.fullmatch(text), f"Invalid e-seimas.lrs.lt identifier {doc_id!r}")
    return f"https://e-seimas.lrs.lt/portal/legalAct/lt/TAP/{text}"


def rtk_url(path=""):
    return f"https://www.rtk.lt/{str(path).lstrip('/')}"


def lkc_url(path=""):
    return f"https://www.lkc.lt/{str(path).lstrip('/')}"


def resolve(*, tar_id=None, eseimas_id=None, rtk_path="", lkc_path=""):
    """Build explicit official Lithuanian primary-source URLs."""
    urls = {
        "rtk": rtk_url(rtk_path),
        "lkc": lkc_url(lkc_path),
    }
    if tar_id is not None:
        urls["etar"] = etar_url(tar_id)
    if eseimas_id is not None:
        urls["eseimas"] = eseimas_url(eseimas_id)
    return {"country": "LT", "urls": urls}


def read(record):
    """Validate a structured Lithuanian LRTK or LKC legal/funding record."""
    require(isinstance(record, dict), "Expected a dictionary for Lithuanian record")
    for key in ("id", "title", "authority", "legal_stage", "source_url"):
        require(
            isinstance(record.get(key), str) and record[key].strip(),
            f"Missing required Lithuanian schema field {key!r}",
        )
    validate_stage(record["legal_stage"])
    url = record["source_url"].strip()
    require(
        url.startswith("https://")
        and any(
            host in url
            for host in ("e-tar.lt", "e-seimas.lrs.lt", "rtk.lt", "lkc.lt")
        ),
        "Lithuanian source_url must point to an official LT host (e-tar.lt/e-seimas.lrs.lt/rtk.lt/lkc.lt)",
    )
    if "payment_stage" in record and record["payment_stage"] is not None:
        validate_payment_stage(record["payment_stage"])
    return dict(record)


def _index_allocations(rows, label):
    require(isinstance(rows, list) and len(rows) > 0, f"{label} allocation snapshot is empty")
    by_project = {}
    for item in rows:
        require(isinstance(item, dict), f"Malformed item in {label} snapshot")
        for req in ("project_id", "title", "order_id"):
            require(
                isinstance(item.get(req), str) and item[req].strip(),
                f"Missing {req!r} in {label} allocation item",
            )
        amt = item.get("amount_eur")
        require(
            type(amt) in (int, float) and amt >= 0,
            f"Invalid amount_eur in {label} allocation item {item.get('project_id')!r}",
        )
        pstage = item.get("payment_stage", "allocated")
        validate_payment_stage(pstage)
        pid = norm(item["project_id"])
        require(pid not in by_project, f"Duplicate project_id {pid!r} in {label} snapshot")
        by_project[pid] = {
            "project_id": pid,
            "title": norm(item["title"]),
            "order_id": norm(item["order_id"]),
            "amount_eur": amt,
            "payment_stage": pstage,
            "replaces_order_id": norm(item["replaces_order_id"])
            if item.get("replaces_order_id")
            else None,
        }
    return by_project


def compare(before_snapshot, after_snapshot):
    """Diff two LKC allocation snapshots, separating replacement from true addition."""
    before = _index_allocations(before_snapshot, "before")
    after = _index_allocations(after_snapshot, "after")

    replacements = []
    additions = []
    removed = []
    unchanged = []
    naive_overcount = 0

    for pid in sorted(set(before) | set(after)):
        old = before.get(pid)
        new = after.get(pid)
        if old and new:
            if old["order_id"] == new["order_id"] and old["amount_eur"] == new["amount_eur"]:
                unchanged.append(pid)
            elif old["order_id"] == new["order_id"] and old["amount_eur"] != new["amount_eur"]:
                require(
                    False,
                    f"Ambiguous amount change for {pid} under identical order_id {old['order_id']}",
                )
            else:
                if new["replaces_order_id"] is not None:
                    require(
                        new["replaces_order_id"] == old["order_id"],
                        f"Replacement chain mismatch for {pid}: expected {old['order_id']}, got {new['replaces_order_id']}",
                    )
                delta = new["amount_eur"] - old["amount_eur"]
                naive_overcount += old["amount_eur"]
                replacements.append(
                    {
                        "project_id": pid,
                        "title": new["title"],
                        "prior_order_id": old["order_id"],
                        "new_order_id": new["order_id"],
                        "prior_amount_eur": old["amount_eur"],
                        "new_amount_eur": new["amount_eur"],
                        "net_delta_eur": delta,
                        "classification": "replacement",
                        "do_not_sum_with_prior": True,
                        "payment": classify_payment_stage(new["payment_stage"]),
                    }
                )
        elif new and not old:
            additions.append(
                {
                    "project_id": pid,
                    "title": new["title"],
                    "order_id": new["order_id"],
                    "amount_eur": new["amount_eur"],
                    "net_delta_eur": new["amount_eur"],
                    "classification": "addition",
                    "payment": classify_payment_stage(new["payment_stage"]),
                }
            )
        else:
            removed.append(
                {
                    "project_id": pid,
                    "title": old["title"],
                    "order_id": old["order_id"],
                    "prior_amount_eur": old["amount_eur"],
                    "net_delta_eur": -old["amount_eur"],
                    "classification": "removed",
                }
            )

    total_before = sum(x["amount_eur"] for x in before.values())
    total_after = sum(x["amount_eur"] for x in after.values())
    has_changes = bool(replacements or additions or removed)
    any_unpaid = any(
        not classify_payment_stage(x["payment_stage"])["counts_as_paid"] for x in after.values()
    )
    return {
        "country": "LT",
        "gate": "allocation-replacement-diff",
        "action": "REVIEW" if has_changes else "MATCH",
        "replacements": replacements,
        "additions": additions,
        "removed": removed,
        "unchanged": unchanged,
        "total_before_eur": total_before,
        "total_after_eur": total_after,
        "net_delta_eur": total_after - total_before,
        "naive_sum_overcount_eur": naive_overcount,
        "contains_pre_payment_allocations": any_unpaid,
        "payment_notice": (
            "Allocation orders are not disbursements or payments; verify contract and payment records separately."
            if any_unpaid
            else "All after-snapshot entries are marked disbursed or paid."
        ),
    }


def check(record, *, as_of):
    """Verify legal stage and optional payment stage of a Lithuanian LRTK or LKC record."""
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    rec = read(record)
    stage = classify_stage(
        declared_stage=rec["legal_stage"],
        as_of=as_of,
        commencement=rec.get("commencement_date"),
        repealed_on=rec.get("repealed_date"),
    )
    payment = (
        classify_payment_stage(rec["payment_stage"])
        if rec.get("payment_stage")
        else None
    )
    return {
        "country": "LT",
        "id": rec["id"],
        "title": rec["title"],
        "authority": rec["authority"],
        "source_url": rec["source_url"],
        "as_of": as_of.isoformat(),
        "action": stage["action"],
        "stage": stage,
        "payment": payment,
    }


def fingerprints(passages, expected=None):
    if expected is None:
        return fingerprint_passages(passages)
    return verify_fingerprints(passages, expected)


def parse_statute_snapshot(raw_text_or_xml, *, expected_sha256=None, source_url=None,
                           retrieved_on=None):
    """Tier 2: verify a saved official export by SHA-256 and split it into numbered units."""
    from nb_law_routes.countries.base import parse_statute_snapshot as _parse

    return _parse(raw_text_or_xml, country="LT", expected_sha256=expected_sha256,
                  source_url=source_url, retrieved_on=retrieved_on)
