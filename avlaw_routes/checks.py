"""Narrow, manually reviewed examples. Changed inputs suspend the old conclusion."""

import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urljoin

from avlaw_routes import denmark as dk
from avlaw_routes.sources import Page, digest, one, require, sheet

REVIEWED = json.loads(
    (Path(__file__).parent / "examples" / "fingerprints.json").read_text(encoding="utf-8")
)
OPUS = "https://opus.obs.coe.int/legislations/export/full/"
SLKS = "https://slks.dk/omraader/medier-og-tech/kulturbidraget/"
NO = "https://lovdata.no/dokument/LTI/"


def guard(label, text):
    actual = digest(text)
    require(REVIEWED[label] == actual, f"{label} changed. Read the new passage. SHA256 {actual}")


def passage(text, start, end):
    require(text.count(start) == 1, f"Ambiguous or missing anchor {start}")
    rest = text.partition(start)[2]
    require(end in rest, f"Missing end marker {end}")
    return rest.partition(end)[0].strip()


def vod_rows(book, country):
    rows = sheet(book, "Article 13 (2)")

    def after(key, offset):
        return min(
            (i for i, row in rows.items() if i > offset and row.get("A") == key), default=None
        )

    v = one((i for i, row in rows.items() if row.get("A") == "VOD services"), "VOD")
    d = after("Domestic financial obligations", v)
    require(d, "Missing VOD domestic heading")
    t = after("Targeting financial obligations", d)
    require(t, "Missing VOD targeting heading")
    e = after("Country", t)
    require(e, "Missing heading after VOD targeting")
    out = {}
    for key, lo, hi in (("domestic", d, t), ("targeting", t, e)):
        out[key] = one(
            ((i, row) for i, row in rows.items() if lo < i < hi and row.get("A") == country),
            f"{key} {country}",
        )
    return out


def opus_dk(fetch, law_url):
    book = fetch(OPUS)

    def results(category):
        return Page(
            fetch(
                "https://opus.obs.coe.int/ws/legislations/search",
                form={"category": category, "topic_id": 4, "country_id": 5},
            )
        )

    national, summary = results("transpositions"), results("indicators")
    rows = sheet(book, "DK")
    i, row = one(
        (
            (i, r)
            for i, r in rows.items()
            if r.get("F") == law_url and r.get("C") == "Chapter 2, Article 4"
        ),
        "Denmark national citation",
    )
    text = row["B"]
    require(
        national.text.count(text) == 1 and law_url in national.links,
        "The OPUS online transposition or its link differs from the export",
    )
    guard("OPUS DK national 4", text)
    require("(4) The Agency" in text and "75" not in text, "Check the national excerpt")
    indicators = {}
    for key, (n, r) in vod_rows(book, "Denmark").items():
        guard("OPUS DK VOD indicator", r["G"])
        require(summary.text.count(r["G"]) == 2, "Compare OPUS online indicators with the export")
        require("more than 5%" in r["G"] and "less than 5%" in r["G"], "Check 5% boundary")
        indicators[key] = f"Article 13 (2)!G{n}"
    return {
        "national": f"DK!B{i}",
        "statute_link": f"DK!F{i}",
        "matches_web_search": True,
        "paragraph_count": len(re.findall(r"\(\d+\) [A-Z]", text)),
        "indicators": indicators,
        "review": "National item (4) covers collection. Test the definition against the linked act. "
        "Both summary indicators leave exactly 5% unspecified.",
    }


def slks(fetch, law_url):
    page = Page(fetch(SLKS))
    require(law_url in page.links, "SLKS no longer links the reviewed act")
    definition = passage(
        page.text, "Hvordan defineres nyt dansk indhold?", "En investering betragtes som ny"
    )
    guard("DK SLKS definition", definition)
    require(
        "eller hvis" in definition and definition.count("Mere end 50 %") == 2,
        "Check the logical connector in guidance",
    )
    path = one(
        (
            x
            for x in page.links
            if "/Template_for_reporting_investments_" in x and x.lower().endswith(".xlsx")
        ),
        "SLKS reporting template",
    )
    form_url = urljoin(SLKS, path)
    fields = sheet(fetch(form_url), "Ark1")[2]
    require(
        fields == dict(zip("ABCD", ["Title", "Genre", "Amount invested", "Investment year"])),
        "Changed reporting fields",
    )
    return {
        "url": SLKS,
        "heading": "Hvordan defineres nyt dansk indhold?",
        "wording": "language OR budget OR filming",
        "form": form_url,
        "headers": list(fields.values()),
    }


def denmark(fetch):
    seed = one(dk.by_article(fetch, 9952), "MERLIN 9952 bill")
    rows = [seed, *dk.same_title(fetch, seed)]
    cited = dk.by_article(fetch, 10092)
    require(
        {r["id"] for r in rows} == {r["id"] for r in cited},
        "MERLIN references and independent title search diverge",
    )
    refs = {(r["Periode"]["kode"], dk.number(r["nummer"])): r for r in rows}
    require(set(refs) == {("20231", 70), ("20231", 159)}, "Recheck the MERLIN bill links")
    old, new = refs["20231", 70], refs["20231", 159]
    require(
        dk.summary(old)["status"] == "Bortfaldet" and dk.summary(old)["law"] is None,
        "Check L 70 disposition",
    )
    law = dk.summary(new)["law"]
    require(law and law["number"] == "615" and law["signed"] == "2024-06-11", "Check L 159")
    archive_url, archive = dk.document(fetch, old, "voted")
    draft_url, draft = dk.document(fetch, new, "introduced")
    clues = dk.refiling_clues(seed, draft)
    require(
        seed["id"] == old["id"] and clues["nearby_refiling_phrase"],
        "Recheck the bill history in L 159 explanatory notes",
    )
    voted_url, voted = dk.document(fetch, new, "voted")
    url, act = dk.document(fetch, new, "law")
    former, proposed, final = [dk.section(doc, 4) for doc in (archive, draft, act)]
    guard("DK L70 voted 4", "\n".join(former))
    guard("DK L159 introduced 4", "\n".join(proposed))
    for n in (4, 5, 9, 13):
        guard(f"DK 615 as published {n}", "\n".join(dk.section(act, n)))
    require(final == dk.section(voted, 4), "Voted and published §4 differ")
    require(
        "og derudover" in proposed[3] and "50 pct." not in final[3] and "75 pct." in final[3],
        "Check the territorial criteria",
    )
    require("investerer under 5 pct." in final[1], "Check the threshold")
    require(
        "territorial demands were removed" in Page(fetch(dk.MERLIN + "10092")).text,
        "Recheck the MERLIN account",
    )
    guidance = slks(fetch, url.removesuffix("/xml"))
    evidence = opus_dk(fetch, url.removesuffix("/xml"))
    require(evidence["paragraph_count"] == len(former) != len(final), "Recheck subsection count")
    return {
        "action": "REVIEW",
        "question": "Can local spending alone support counting a title?",
        "start": dk.MERLIN + "9952",
        "cross_check": dk.MERLIN + "10092",
        "L159_explanatory_notes": clues,
        "bills": list(map(dk.summary, rows)),
        "voted_L70": {"url": archive_url, "subsections_in_4": len(former), "4(4)": "collection"},
        "introduced_L159": {"url": draft_url, "4(4)": "language AND (budget OR filming)"},
        "voted_L159": {"url": voted_url, "section_4_matches_act": True},
        "published_615": {
            "url": url,
            "subsections_in_4": len(final),
            "4(4)": "75% language criterion. No territorial alternative here.",
            "9(1), (3)": "Annual investment statement and independent auditor assurance.",
            "13(1)": "2024-07-01",
        },
        "agency": guidance,
        "opus": evidence,
        "next": "Request the legal basis for the alternative before relying on local spend. "
        "Review the translation source separately from the 5% boundary.",
    }


def timing(as_of, start):
    return "WATCH" if as_of < start else "RECHECK_CURRENT_TEXT"


def norway(fetch, as_of):
    # These are pinned public instruments, not a general Lovdata search engine.
    act = NO + "lov/2025-02-28-2"
    order = NO + "forskrift/2026-11-27-2510"
    reporting = NO + "forskrift/2026-11-27-2523"
    a, b, c = (Page(fetch(url)).text for url in (act, order, reporting))
    require(
        "LOV-2025-02-28-2" in a
        and "LOV-2025-02-28-2" in b
        and "FOR-2026-11-27-2510" in b
        and "FOR-2026-11-27-2523" in c,
        "Review Norwegian instrument identities",
    )
    scope = passage(a, "Ny § 2-22 skal lyde:", "Ny § 2-23 skal lyde:")
    entry = passage(b, "Følgende trer i kraft", "Endringsloven del VI")
    duty = passage(c, "§ 2-10. Rapportering", "Rapporten skal sendes digitalt")
    guard("NO 2-22", scope)
    guard("NO commencement", entry)
    guard("NO investment report", duty)
    require(
        "minst 4 pst." in scope
        and "§§ 2-22 og 2-23" in entry
        and "1. januar 2027" in entry
        and "1. september 2028" in duty
        and "Forskriften trer i kraft 1. januar 2027" in c,
        "Review dates or scope",
    )
    cells = {}
    for kind, (n, row) in vod_rows(fetch(OPUS), "Norway").items():
        require(
            row.get("B") == row.get("C") == "No", "Re-read the OPUS direct contributions fields"
        )
        cells[kind] = f"Article 13 (2)!B{n}:C{n}"
    start = date(2027, 1, 1)
    return {
        "action": timing(as_of, start),
        "as_of": as_of.isoformat(),
        "question": "Does the future investment obligation require a present-tense correction?",
        "act": act,
        "scope": "§ 2-22, at least 4% for covered providers, subject to exceptions",
        "commencement_order": order,
        "sections": ["2-22", "2-23"],
        "start_in_order": start.isoformat(),
        "reporting_order": reporting,
        "first_investment_report_due_under_2_10": "2028-09-01",
        "opus_snapshot": cells,
        "next": "Keep the OPUS snapshot dated. Verify later amendments at commencement. "
        "The separate turnover return is outside this check.",
    }
