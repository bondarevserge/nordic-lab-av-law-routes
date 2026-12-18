"""Narrow, manually reviewed examples. Changed inputs suspend the old conclusion."""

import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urljoin

from nb_law_routes import denmark as dk
from nb_law_routes.countries.base import classify_stage
from nb_law_routes.finlex.akn import parse_akn
from nb_law_routes.sources import Page, digest, norm, one, require, sheet

REVIEWED = json.loads(
    (Path(__file__).parent / "examples" / "fingerprints.json").read_text(encoding="utf-8")
)
SLKS = "https://slks.dk/omraader/medier-og-tech/kulturbidraget/"
NO = "https://lovdata.no/dokument/LTI/"
NO_LOVVEDTAK_2_2026_2027 = (
    "https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Beslutninger/"
    "Lovvedtak/2026-2027/vedtak-202627-002/"
)
FI_1230_2026_WEB_FIN = "https://www.finlex.fi/fi/lainsaadanto/saadoskokoelma/2026/1230"
FI_1230_2026_WEB_SWE = "https://www.finlex.fi/sv/lagstiftning/forfattningssamling/2026/1230"
FI_1230_2026_AKN_FIN = (
    "https://opendata.finlex.fi/finlex/avoindata/v1/akn/fi/act/statute/2026/1230/fin@"
)
FI_1230_2026_AKN_SWE = (
    "https://opendata.finlex.fi/finlex/avoindata/v1/akn/fi/act/statute/2026/1230/swe@"
)


def guard(label, text):
    actual = digest(text)
    require(REVIEWED[label] == actual, f"{label} changed. Read the new passage. SHA256 {actual}")


def passage(text, start, end):
    require(text.count(start) == 1, f"Ambiguous or missing anchor {start}")
    rest = text.partition(start)[2]
    require(end in rest, f"Missing end marker {end}")
    return rest.partition(end)[0].strip()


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


DK_L70_SAG = 96448
DK_L159_SAG = 98113


def denmark_records(fetch):
    """Folketing ODA cases for L 70 (lapsed) and L 159 (enacted as Act 615 of 11 June 2024)."""
    old, new = dk.record(fetch, DK_L70_SAG), dk.record(fetch, DK_L159_SAG)
    require(
        (old["Periode"]["kode"], dk.number(old["nummer"])) == ("20231", 70),
        "ODA Sag(96448) is no longer 2023-24 L 70",
    )
    require(
        (new["Periode"]["kode"], dk.number(new["nummer"])) == ("20231", 159),
        "ODA Sag(98113) is no longer 2023-24 L 159",
    )
    old_s, new_s = dk.summary(old), dk.summary(new)
    require(old_s["status"] == "Bortfaldet" and old_s["law"] is None, "Check L 70 disposition")
    require(
        "Forslaget blev vedtaget." in (old.get("afstemningskonklusion") or ""),
        "L 70: a recorded positive vote was expected; recheck before relying on the lapse trap",
    )
    law = new_s["law"]
    require(law and law["number"] == "615" and law["signed"] == "2024-06-11", "Check L 159")
    return old, new


def denmark(fetch):
    """Folketing ODA -> retsinformation.dk ELI XML -> SLKS guidance. No secondary database."""
    old, new = denmark_records(fetch)
    peers = dk.same_title(fetch, old)
    require(
        [p["id"] for p in peers] == [new["id"]],
        "Independent ODA title search does not return exactly L 159 as the same-title peer",
    )
    archive_url, archive = dk.document(fetch, old, "voted")
    draft_url, draft = dk.document(fetch, new, "introduced")
    clues = dk.refiling_clues(old, draft)
    require(clues["nearby_refiling_phrase"], "Recheck the bill history in L 159 explanatory notes")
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
    guidance = slks(fetch, url.removesuffix("/xml"))
    return {
        "action": "REVIEW",
        "question": "Can local spending alone support counting a title?",
        "start": f"{dk.ODA}({DK_L70_SAG})",
        "enacted_case": f"{dk.ODA}({DK_L159_SAG})",
        "L159_explanatory_notes": clues,
        "bills": [dk.summary(old), dk.summary(new)],
        "trap": "L 70 was voted through but lapsed (Bortfaldet) without royal assent; "
        "only L 159 became law (Act 615 of 11 June 2024).",
        "voted_L70": {"url": archive_url, "subsections_in_4": len(former)},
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
        "next": "Request the legal basis for the guidance alternative before relying on local "
        "spend. The SLKS FAQ is guidance, not the Act.",
    }


def timing(as_of, start):
    return "WATCH" if as_of < start else "RECHECK_CURRENT_TEXT"


NO_STORTINGET_SAK = 200243
NO_STORTINGET_SAK_URL = (
    f"https://data.stortinget.no/eksport/sak?sakid={NO_STORTINGET_SAK}&format=json"
)


NO_RELEASE_2026_11_27 = {
    "source": "Ministry of Culture and Equality press release, 27 November 2026",
    "url": "https://www.regjeringen.no/no/aktuelt/strommetjenestene-palegges-investeringsplikt-"
    "fra-nyttar/id3195120/",
    "wording": "Investeringer som overstiger investeringsplikten ett år kan trekkes fra i "
    "påfølgende år",
    "read_on": "2026-12-18",
}
NO_CARRY_FORWARD_2_22 = "ett eller begge av de to påfølgende regnskapsårene"
NO_EEA_REFERENCE = "EØS-avtalen vedlegg XI nr. 5p"


def parse_norway_investment(act_text, order_text, reporting_text, as_of, *, guarded=True):
    """Read LOV-2025-02-28-2 § 2-22, FOR-2026-11-27-2510 and FOR-2026-11-27-2523 § 2-10.

    guarded=True also compares each passage with the reviewed fingerprint, so a changed
    official text suspends the conclusion. Tests pass guarded=False with fixture text.
    """
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    a, b, c = act_text, order_text, reporting_text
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
    if guarded:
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
    flat_scope = norm(scope)
    window = 2 if NO_CARRY_FORWARD_2_22 in flat_scope else None
    review = []
    if window is None:
        review.append("§ 2-22 carry-forward sentence not found in the expected wording; "
                      "read the current § 2-22 before stating how surplus investment is credited.")
    else:
        review.append(
            "The ministry press release of 27 November 2026 says surplus investment 'kan trekkes "
            "fra i påfølgende år', which does not state the statutory window. § 2-22 allows the "
            "surplus to be counted in one or both of the two following financial years. Cite the "
            "statute, not the release."
        )
    shortfall = "påfølgende regnskapsår" in norm(c.partition("§ 2-10. Rapportering")[2])
    start = date(2027, 1, 1)
    return {
        "action": timing(as_of, start),
        "as_of": as_of.isoformat(),
        "question": "Does the future investment obligation require a present-tense correction?",
        "act": NO + "lov/2025-02-28-2",
        "amends": "Broadcasting Act (kringkastingsloven), LOV-1992-12-04-127",
        "scope": "§ 2-22, at least 4% for covered providers, subject to exceptions",
        "commencement_order": NO + "forskrift/2026-11-27-2510",
        "sections": ["2-22", "2-23"],
        "start_in_order": start.isoformat(),
        "reporting_order": NO + "forskrift/2026-11-27-2523",
        "first_investment_report_due_under_2_10": "2028-09-01",
        "carry_forward": {
            "statute": "LOV-2025-02-28-2, § 2-22 (paragraph on surplus investment)",
            "window_following_financial_years": window,
            "statute_wording": NO_CARRY_FORWARD_2_22 if window else None,
            "shortfall_rule": "FOR-2026-11-27-2523 § 2-10: Medietilsynet may order the missing "
            "amount invested in the following financial year" if shortfall else None,
            "press_release": dict(NO_RELEASE_2026_11_27),
        },
        "eea_reference_in_reporting_regulation": NO_EEA_REFERENCE in c,
        "review": review,
        "fingerprints_checked": guarded,
        "next": "Verify later amendments at commencement. "
        "The separate turnover return is outside this check.",
    }


def norway_investment(fetch, as_of):
    """Lovdata: Act LOV-2025-02-28-2 (§ 2-22), commencement order FOR-2026-11-27-2510,
    reporting regulation FOR-2026-11-27-2523."""
    act = NO + "lov/2025-02-28-2"
    order = NO + "forskrift/2026-11-27-2510"
    reporting = NO + "forskrift/2026-11-27-2523"
    a, b, c = (Page(fetch(url)).text for url in (act, order, reporting))
    return parse_norway_investment(a, b, c, as_of, guarded=True)


_NET_DATE = re.compile(r"/Date\((-?\d+)([+-]\d{4})?\)/")


def stortinget_date(value):
    """Parse Stortinget dates (/Date(ms+zone)/, dd.mm.yyyy, ISO). Year 0001 = no event."""
    if value in (None, ""):
        return None
    text = str(value).strip()
    m = _NET_DATE.fullmatch(text)
    if m:
        ms = int(m[1])
        if ms < 0:
            return None
        from datetime import datetime, timedelta, timezone

        offset = m[2] or "+0000"
        tz = timezone(timedelta(hours=int(offset[1:3]), minutes=int(offset[3:])) *
                      (1 if offset[0] == "+" else -1))
        d = datetime.fromtimestamp(ms / 1000, tz).date()
    else:
        m = re.match(r"(\d{2})\.(\d{2})\.(\d{4})", text) or None
        if m:
            d = date(int(m[3]), int(m[2]), int(m[1]))
        else:
            d = date.fromisoformat(text[:10])
    return None if d.year < 1900 else d


def parse_stortinget_case(raw, *, expected_reference="Lovvedtak 2 (2026-2027)"):
    """Read a data.stortinget.no 'sak' JSON export: legislative steps and their dated events.

    Step 5 ('LOV' / 'Lov') carries the royal assent (sanksjon). A step without dated
    events has not happened, whatever the press says.
    """
    data = json.loads(raw) if isinstance(raw, (bytes, str)) else raw
    require(isinstance(data, dict), "Unexpected Stortinget case export")
    henvisning = norm(str(data.get("henvisning") or ""))
    require(expected_reference in henvisning,
            f"Case reference does not name {expected_reference!r}")
    flow = data.get("saksgang") or {}
    if isinstance(flow, list):
        flow = flow[0] if flow else {}
    steps = flow.get("saksgang_steg_liste") or []
    require(isinstance(steps, list) and steps, "No legislative steps in the case export")
    out = []
    for step in steps:
        events = []
        for ev in step.get("saksgang_hendelse_liste") or []:
            when = stortinget_date(ev.get("dato"))
            events.append({"id": ev.get("id"), "date": when.isoformat() if when else None,
                           "reference": ev.get("publikasjonsReferanse")})
        out.append({
            "number": int(step.get("steg_nummer") or len(out) + 1),
            "id": step.get("id"),
            "name": step.get("navn"),
            "not_applicable": bool(step.get("uaktuell")),
            "events": events,
            "dated": [e for e in events if e["date"]],
        })
    by_number = {s["number"]: s for s in out}
    second = by_number.get(4)
    law_step = by_number.get(5)
    require(law_step is not None and (law_step["id"] or "").upper() == "LOV",
            "Step 5 'LOV' missing from the case export; the format changed")
    adopted_on = max((e["date"] for e in (second or {}).get("dated", [])), default=None)
    assent_events = law_step["dated"]
    return {
        "case_id": data.get("id"),
        "reference": henvisning,
        "short_title": norm(str(data.get("korttittel") or "")),
        "completed_flag": data.get("ferdigbehandlet"),
        "steps": [{k: s[k] for k in ("number", "id", "name", "not_applicable", "events")}
                  for s in out],
        "second_reading_date": adopted_on,
        "step_5_lov_events": assent_events,
        "assent_recorded": bool(assent_events),
    }


def norway_lovvedtak_status(raw, as_of):
    case = parse_stortinget_case(raw)
    if case["assent_recorded"]:
        stage = "assented"
        action = "REVIEW"
        note = ("Step 5 'LOV' carries a dated event: check the King in Council resolution, "
                "the Lovdata publication and the commencement provision before citing §57(4).")
    else:
        stage = "adopted" if case["second_reading_date"] else "tabled"
        action = "WATCH"
        note = ("No dated event under step 5 'LOV': royal assent (sanksjon) is not recorded. "
                "Lovvedtak 2 (2026-2027) is adopted text, not law in force.")
    return {
        "action": action,
        "as_of": as_of.isoformat() if hasattr(as_of, "isoformat") else str(as_of),
        "instrument": "Lovvedtak 2 (2026-2027), § 57(4) direct injection",
        "source": NO_STORTINGET_SAK_URL,
        "stage": stage,
        "case": case,
        "next": note,
    }


def norway(fetch, as_of):
    """Lovdata investment obligation plus the Stortinget assent gate for Lovvedtak 2."""
    out = norway_investment(fetch, as_of)
    out["lovvedtak_2_2026_2027"] = norway_lovvedtak_status(fetch(NO_STORTINGET_SAK_URL), as_of)
    return out


def denmark_review_gate(published_sec4_text, guidance_text):
    """Offline check of Act 615 §4(4) language rule against SLKS FAQ spending/filming wording."""
    pub = norm(published_sec4_text)
    faq = norm(guidance_text)
    pub_has_75_lang = "75 pct." in pub and "50 pct." not in pub
    faq_has_alt = "eller hvis" in faq and faq.count("Mere end 50 %") >= 2
    diverges = pub_has_75_lang and faq_has_alt
    return {
        "action": "REVIEW" if diverges else "UNRESOLVED",
        "published_75pct_language_only": pub_has_75_lang,
        "guidance_has_spending_or_filming_alternative": faq_has_alt,
        "diverges": diverges,
        "statute": "https://www.retsinformation.dk/eli/lta/2024/615",
        "guidance": SLKS,
        "next": (
            "Keep the spending alternative open pending a controlling legal basis; "
            "§9 requires an annual investment statement with independent auditor assurance."
            if diverges
            else "Primary texts do not match the reviewed divergence pattern; inspect manually."
        ),
    }


FI_DECISION_7880_URL = "https://valtioneuvosto.fi/paatokset/paatos?decisionId=7880"
FI_DECISION_7880_NOTE = (
    "7880 is the Government decision-register record for this item: the President's official "
    "list for the presidential session of 11 December 2026 (presidentti.fi, read 18 December "
    "2026) links the item 'HE 194/2026 vp; EV 192/2026 vp' under the Ministry of Education and "
    "Culture to valtioneuvosto.fi decisionId=7880. The record page itself refused the web reader "
    "(HTTP 403); open " + FI_DECISION_7880_URL + " to read it."
)
FI_1230_S4_REVIEW = {
    "action": "REVIEW",
    "question": "In which order do the § 4 conditions apply?",
    "text": "§ 4(1) requires that more than half of total investment in new audiovisual "
    "content go to scripted film, documentary or drama series; § 4(2) separately requires "
    "new or acquired content to be more than half in Finnish, Swedish or Sami and closely "
    "linked to Finland. The Act does not say whether the more-than-half share is measured "
    "before or after the § 4(2) conditions are applied. An earlier local reading reported "
    "this ordering as ambiguous.",
    "decided_by": "Liikenne- ja viestintävirasto (Traficom) confirms qualifying investments "
    "under § 8(3); no guidance on this point has been traced here.",
    "carry_forward": "§ 4(4): surplus counts toward the next financial year only, and only "
    "for production or co-production of new content.",
}


def parse_finland_1230(raw_fin, raw_swe, as_of):
    """Verify Finland Act 1230/2026 AKN XML while keeping Decision 7880 and EV 192/2026 vp visible."""
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    doc_fin = parse_akn(
        dict(id="1230/2026", language="fin", series="statute", version=""),
        raw_fin,
    )
    doc_swe = parse_akn(
        dict(id="1230/2026", language="swe", series="statute", version=""),
        raw_swe,
    )
    require(doc_fin.validate() == "parsed", "Finnish 1230/2026 AKN did not parse cleanly")
    require(doc_swe.validate() == "parsed", "Swedish 1230/2026 AKN did not parse cleanly")
    fin_text = norm(" ".join(u.text for u in doc_fin.units))
    swe_text = norm(" ".join(u.text for u in doc_swe.units))
    require(
        "1 päivänä tammikuuta 2027" in fin_text and "1 januari 2027" in swe_text,
        "Commencement clause (§16) for 2027-01-01 not confirmed in both languages",
    )
    raw_fin_str = raw_fin.decode("utf-8", errors="ignore")
    raw_swe_str = raw_swe.decode("utf-8", errors="ignore")
    has_parliament_refs = (
        "HE 194/2026" in raw_fin_str
        and "EV 192/2026" in raw_fin_str
        and "RP 194/2026" in raw_swe_str
        and "RSv 192/2026" in raw_swe_str
    )
    require(has_parliament_refs, "Expected HE/RP 194/2026 and EV/RSv 192/2026 in 1230/2026 XML")
    commencement = date(2027, 1, 1)
    stage = classify_stage(
        declared_stage="published",
        as_of=as_of,
        commencement=commencement,
    )
    flat_fin = norm(raw_fin_str)
    flat_swe = norm(raw_swe_str)
    eu_basis = {
        "provision": "§ 1, fifth paragraph",
        "directive": "Directive (EU) 2018/1808",
        "article": "Article 13(2)",
        "found_fin": "2018/1808 13 artiklan 2 kohta" in flat_fin,
        "found_swe": "artikel 13.2" in flat_swe and "2018/1808" in flat_swe,
    }
    carry_fin = "seuraavan tilikauden velvollisuutta" in flat_fin
    committee = bool(re.search(r"Si\s?VM 10/2026", raw_fin_str)) and bool(
        re.search(r"KuUB 10/2026", raw_swe_str))
    return {
        "action": stage["action"],
        "as_of": as_of.isoformat(),
        "statute": "1230/2026",
        "title_fin": doc_fin.title,
        "title_swe": doc_swe.title,
        "presidential_confirmation": {
            "decision": "Decision 7880",
            "decision_source": FI_DECISION_7880_NOTE,
            "date": doc_fin.issued or "2026-12-11",
        },
        "parliamentary_trail": {
            "government_bill": "HE 194/2026 vp / RP 194/2026 rd",
            "committee_report": "SiVM 10/2026 vp / KuUB 10/2026 rd" if committee else None,
            "parliament_reply": "EV 192/2026 vp / RSv 192/2026 rd",
        },
        "eu_basis": eu_basis,
        "section_4": dict(FI_1230_S4_REVIEW,
                          carry_forward_next_year_only=carry_fin or None),
        "published_date": doc_fin.published,
        "commencement_date": commencement.isoformat(),
        "stage": stage,
        "finlex_1230_verified": True,
        "unresolved_check": False,
        "urls": {
            "web_fin": FI_1230_2026_WEB_FIN,
            "web_swe": FI_1230_2026_WEB_SWE,
            "akn_fin": FI_1230_2026_AKN_FIN,
            "akn_swe": FI_1230_2026_AKN_SWE,
        },
        "digests": {
            "fin_text_sha256": doc_fin.summary()["text_sha256"],
            "swe_text_sha256": doc_swe.summary()["text_sha256"],
        },
        "next": (
            "Act 1230/2026 is published (reconciling Decision 7880 and EV 192/2026 vp) "
            "but does not enter into force until 2027-01-01. Keep pre-commencement status distinct."
        ),
    }


def finland_investment_act(fetch, as_of):
    """Live check for Finlex 1230/2026; keeps Decision 7880 and EV 192/2026 vp visible on error."""
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    try:
        raw_fin = fetch(FI_1230_2026_AKN_FIN)
        raw_swe = fetch(FI_1230_2026_AKN_SWE)
        return parse_finland_1230(raw_fin, raw_swe, as_of)
    except Exception as exc:
        return {
            "action": "REVIEW",
            "as_of": as_of.isoformat(),
            "statute": "1230/2026",
            "presidential_confirmation": {
                "decision": "Decision 7880",
                "date": "2026-12-11",
            },
            "parliamentary_trail": {
                "government_bill": "HE 194/2026 vp",
                "parliament_reply": "EV 192/2026 vp",
            },
            "finlex_1230_verified": False,
            "unresolved_check": True,
            "error": f"{type(exc).__name__}: {exc}",
            "urls": {
                "web_fin": FI_1230_2026_WEB_FIN,
                "web_swe": FI_1230_2026_WEB_SWE,
                "akn_fin": FI_1230_2026_AKN_FIN,
                "akn_swe": FI_1230_2026_AKN_SWE,
            },
            "next": (
                "Primary Finlex 1230/2026 check did not complete. Keep Decision 7880 (11 Dec 2026) "
                "and EV 192/2026 vp visible alongside this unresolved-check flag."
            ),
        }


def parse_norway_lovvedtak_2(text, as_of, *, stage="adopted"):
    """Offline check for Norway Lovvedtak 2 (2026-2027) §57(4) pure direct-injection rule."""
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    body = norm(text)
    anchor = "Dersom et kringkastingsforetak overfører sine programbærende signaler til en signaldistributør"
    require(anchor in body, "Missing Lovvedtak 2 §57(4) pure direct-injection opening clause")
    require(
        "uten at allmennheten får tilgang til dem" in body
        and "én enkelt overføring til allmennheten" in body
        and "Videresendingsreglene i tredje ledd" in body,
        "Missing cumulative direct-injection or retransmission-equivalence elements in §57(4)",
    )
    end_marker = "Nåværende fjerde og femte ledd"
    if end_marker in body:
        clause = passage(body, anchor, end_marker)
        clause = anchor + " " + clause if clause else anchor
    else:
        clause = body[body.index(anchor) : body.index(anchor) + 600]
    stage_info = classify_stage(declared_stage=stage, as_of=as_of)
    return {
        "action": stage_info["action"],
        "as_of": as_of.isoformat(),
        "instrument": "Lovvedtak 2 (2026-2027)",
        "section": "§ 57(4)",
        "topic": "Pure direct injection (direkteinjeksjon)",
        "url": NO_LOVVEDTAK_2_2026_2027,
        "stage": stage_info,
        "clause_sha256": digest(norm(clause)),
        "elements": {
            "no_public_access_at_injection": True,
            "single_communication_to_public": True,
            "retransmission_rules_apply_correspondingly": True,
        },
        "next": (
            "Adopted by the Storting only; awaiting Royal assent (sanksjon) and commencement order. "
            "Do not cite as in-force Copyright Act wording until assented, published and commenced."
        ),
    }


def norway_direct_injection(fetch, as_of):
    """Live check of Stortinget Lovvedtak 2 (2026-2027) §57(4) pure direct-injection text."""
    page = Page(fetch(NO_LOVVEDTAK_2_2026_2027))
    return parse_norway_lovvedtak_2(page.text, as_of, stage="adopted")
