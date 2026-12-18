"""Small offline examples that keep evidence and assumptions visible."""

from datetime import date

from .rules import compare, load_route


def screening():
    route = load_route()
    return compare(route, **route["example"])


def title_review():
    """Illustrate the stakes under the published section, without deciding eligibility."""
    turnover = 100_000_000
    accepted = 4_900_000
    disputed = 200_000
    variants = []
    for include in (False, True):
        amount = accepted + disputed * include
        below = amount * 100 < turnover * 5
        variants.append(
            dict(
                include_title=include,
                investment_dkk=amount,
                investment_percent=100 * amount / turnover,
                additional_contribution_dkk=turnover * 3 // 100 if below else 0,
            )
        )
    return dict(
        question="Can the provider count the title on Danish spending alone?",
        status="REVIEW",
        hypothetical=True,
        turnover_dkk=turnover,
        other_investment_dkk=accepted,
        disputed_investment_dkk=disputed,
        alternatives=variants,
        limit="Illustrative arithmetic under Act 615 as published. A covered provider, one year, no averaging or foreign credits. The 2% base is common to both cases.",
        decision="Obtain the authority for the spending alternative before relying on it in the statement.",
        act="https://www.retsinformation.dk/eli/lta/2024/615",
        guidance="https://slks.dk/omraader/medier-og-tech/kulturbidraget/",
    )


def render_fi(result):
    when = result["fixed"]
    pending = result["alternatives"]
    amounts = result["outputs"]["standard_permit_fee_eur"]["values"]
    authorities = result["outputs"]["authority"]["values"]

    def day(s):
        d = date.fromisoformat(s)
        return f"{d.day} {('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec').split()[d.month - 1]} {d.year}"

    lines = [
        "FINLAND    Who decides a special-event permit, and what should the organiser budget?",
        f"Decision on {day(when['decision'])}. Screening on {day(when['screening'])}. One permit, no waiver.",
        "",
        "Legally pending       Authority     Standard fee",
    ]
    for stamp, agency, amount in zip(pending, authorities, amounts):
        name = "Kuvi" if agency and agency.endswith("(Kuvi)") else agency or "Review"
        lines.append(f"{day(stamp):22}{name:14}€{amount}")
    lines.extend(
        [
            "",
            "Kuvi inherits pending matters. Earlier cases retain the tariff in force when they became pending.",
            "Confirm when the initiating document reached the competent authority.",
            "Act 511/2025 §7(8), (11)    Decree 971/2025 §7(2)",
            "Use 'fi verify --show-text' to read the Finnish and Swedish sources with English notes.",
        ]
    )
    return "\n".join(lines)


def render_dk(result):
    lo, hi = result["alternatives"]
    gap = lo["additional_contribution_dkk"] - hi["additional_contribution_dkk"]
    return "\n".join(
        [
            "DENMARK    Should a VOD provider count a title on the strength of local spending?",
            f"Illustration with DKK {result['turnover_dkk']:,} turnover. One disputed DKK {result['disputed_investment_dkk']:,} investment.",
            "",
            f"Without the title     {lo['investment_percent']:.1f}% invested    DKK {lo['additional_contribution_dkk']:,} additional contribution",
            f"With the title        {hi['investment_percent']:.1f}% invested    DKK {hi['additional_contribution_dkk']:,} additional contribution",
            "",
            f"DKK {gap:,} depends on title eligibility in this example.",
            "The FAQ lists a spending alternative absent from Act 615 as published, §4(4).",
            "Review its legal basis. The example assumes one year, no averaging or credits.",
            "Run 'check dk' to compare the parliamentary record, the enacted text and the guidance.",
        ]
    )
