"""Multi-date transition and point-in-time gate.

A legal answer often turns on several dates at once: when an application became pending,
when the authority decided, when the triggering event happened, when the new law
commenced and when the first report falls due. If a date that could change the answer is
missing, the gate abstains and names the date. It never fills a gap with a default.
"""

from datetime import date

from .countries.base import classify_stage
from .sources import require

DATE_FACTS = (
    "application_date",
    "decision_date",
    "event_date",
    "commencement_date",
    "first_reporting_date",
)

# Seeded presets. Dates come from the primary texts named in "basis"; a None value is
# deliberately unseeded and forces abstention when a question depends on it.
PRESETS = {
    "fi-1230-2026": {
        "instrument": "Finland, Act 1230/2026 (VOD investment obligation)",
        "basis": "Finlex 1230/2026 § 16 (fin/swe): enters into force 1 January 2027",
        "declared_stage": "published",
        "commencement_date": "2027-01-01",
        "first_reporting_date": None,
        "trigger": "event_date",
        "pending_rule": None,
        "requires": ["event_date"],
    },
    "fi-511-2025-permit-fee": {
        "instrument": "Finland, Act 511/2025 § 7 and Decree 971/2025 § 7 (fee tariff for pending "
        "matters; the authority itself changed to Kuvi for all pending matters)",
        "basis": "Route examples/fi-screening.json, rows agency_date and new_period: Kuvi took "
        "over pending matters on 1 January 2026; matters pending 2024-01-01..2025-12-31 keep the "
        "earlier tariff, matters pending from 2026 take the new one",
        "declared_stage": "in-force",
        "commencement_date": "2026-01-01",
        "first_reporting_date": None,
        "trigger": "application_date",
        "pending_rule": "old_law_for_pending",
        "requires": ["application_date", "decision_date"],
    },
    "no-lov-2025-02-28-2": {
        "instrument": "Norway, LOV-2025-02-28-2 § 2-22 (investment obligation)",
        "basis": "FOR-2026-11-27-2510 (commencement 1 Jan 2027); FOR-2026-11-27-2523 § 2-10 "
        "(first investment report 1 Sep 2028)",
        "declared_stage": "published",
        "commencement_date": "2027-01-01",
        "first_reporting_date": "2028-09-01",
        "trigger": "event_date",
        "pending_rule": None,
        "requires": ["event_date"],
    },
    "dk-615-2024": {
        "instrument": "Denmark, Act 615 of 11 June 2024 (kulturbidragsloven)",
        "basis": "Act 615 § 13(1): in force 1 July 2024",
        "declared_stage": "published",
        "commencement_date": "2024-07-01",
        "first_reporting_date": None,
        "trigger": "event_date",
        "pending_rule": None,
        "requires": ["event_date"],
    },
    "no-lovvedtak-2-2026-2027": {
        "instrument": "Norway, Lovvedtak 2 (2026-2027), Copyright Act § 57(4) direct injection",
        "basis": "Adopted by the Storting 1 Dec 2026; royal assent and commencement not recorded "
        "at seed time",
        "declared_stage": "adopted",
        "commencement_date": None,
        "first_reporting_date": None,
        "trigger": "event_date",
        "pending_rule": None,
        "requires": ["event_date", "commencement_date"],
    },
}


def _d(value, name):
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise ValueError(f"{name} must be YYYY-MM-DD, got {value!r}") from exc


def decide_transition(rule, facts=None, *, as_of=None, question="regime"):
    """Decide which regime governs, or abstain.

    rule: a PRESETS key or a dict with commencement_date, trigger, requires, pending_rule.
    facts: dates known for the case (application_date, decision_date, event_date, ...).
    question: "regime" (which law applies) or "reporting" (is a report due by as_of).
    """
    if isinstance(rule, str):
        require(rule in PRESETS, f"Unknown preset {rule!r}; choose from {sorted(PRESETS)}")
        name, rule = rule, dict(PRESETS[rule])
    else:
        require(isinstance(rule, dict), "rule must be a preset name or a dict")
        name, rule = rule.get("name", "custom"), dict(rule)
    require(question in ("regime", "reporting"), "question must be 'regime' or 'reporting'")
    facts = dict(facts or {})
    unknown = set(facts) - set(DATE_FACTS)
    require(not unknown, f"Unknown facts {sorted(unknown)}; use {DATE_FACTS}")
    dates = {k: _d(facts.get(k), k) for k in DATE_FACTS}
    # Instrument dates come from the rule unless the user supplies a verified override.
    for k in ("commencement_date", "first_reporting_date"):
        if dates[k] is None:
            dates[k] = _d(rule.get(k), k)
    as_of = _d(as_of, "as_of") or date.today()

    base = {
        "rule": name,
        "instrument": rule.get("instrument"),
        "basis": rule.get("basis"),
        "question": question,
        "as_of": as_of.isoformat(),
        "dates": {k: (v.isoformat() if v else None) for k, v in dates.items()},
    }

    required = list(rule.get("requires") or [])
    if question == "regime" and "commencement_date" not in required:
        required.append("commencement_date")
    if question == "reporting":
        required = ["commencement_date", "first_reporting_date"]
    missing = [k for k in required if dates.get(k) is None]
    if missing:
        return dict(
            base,
            action="ABSTAIN",
            missing=missing,
            reason="A date that can change the answer is missing. No default is assumed.",
            next=[f"Confirm {m.replace('_', ' ')} from a primary record." for m in missing],
        )

    conflicts = []
    if dates["application_date"] and dates["decision_date"] and \
            dates["decision_date"] < dates["application_date"]:
        conflicts.append("decision_date is earlier than application_date")
    if dates["event_date"] and dates["event_date"] > as_of:
        conflicts.append("event_date is after as_of: the event has not happened yet")
    if dates["decision_date"] and dates["decision_date"] > as_of:
        conflicts.append("decision_date is after as_of")
    if conflicts:
        return dict(base, action="REVIEW", conflicts=conflicts,
                    reason="The dates contradict each other or the point in time.")

    stage = classify_stage(declared_stage=rule.get("declared_stage", "published"),
                           as_of=as_of, commencement=dates["commencement_date"])
    base["point_in_time_stage"] = stage

    if question == "reporting":
        due = dates["first_reporting_date"]
        return dict(
            base,
            action="REPORT_DUE" if as_of >= due else "NOT_YET_DUE",
            first_report_due=due.isoformat(),
            reason="Reporting follows the dated duty, not adoption or commencement alone.",
        )

    start = dates["commencement_date"]
    trigger_name = rule.get("trigger") or "event_date"
    trigger = dates.get(trigger_name)
    decision = dates.get("decision_date")
    if rule.get("declared_stage") in ("draft", "tabled", "adopted", "assented"):
        return dict(base, action="APPLY_OLD_REGIME", reason="The new text is not law in force "
                    f"(stage {rule.get('declared_stage')}).")
    if decision is not None and decision < start:
        return dict(base, action="APPLY_OLD_REGIME",
                    reason="Decided before commencement: the new rule was not yet in force.")
    if trigger < start:
        if rule.get("pending_rule") == "old_law_for_pending":
            return dict(base, action="APPLY_OLD_REGIME",
                        reason=f"{trigger_name} precedes commencement and the transitional "
                        "provision keeps the earlier rule for pending matters.")
        if decision is None and rule.get("pending_rule") is None and trigger_name != "event_date":
            return dict(base, action="ABSTAIN", missing=["decision_date"],
                        reason="Pending before commencement and no transitional rule is seeded.")
        if trigger_name == "event_date":
            return dict(base, action="APPLY_OLD_REGIME",
                        reason="The event happened before commencement.")
        return dict(base, action="REVIEW",
                    reason="Pending before commencement and no transitional rule is seeded; "
                    "read the transitional provisions.")
    return dict(base, action="APPLY_NEW_REGIME",
                reason=f"{trigger_name} is on or after commencement.")
