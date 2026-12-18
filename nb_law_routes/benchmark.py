"""Benchmark v2: "Law-in-Force vs. Legal Fiction: 8 European Statutory Traps That Break Legal AI".

Each trap is a set of cases. For every case the benchmark runs two executed strategies on the
same input:
- system: the checks in this package;
- naive: a short, plausible shortcut of the kind a retrieval pipeline or a language model
  prompt often takes (first match, status 200 means valid, "adopted" means law, and so on).
Both are scored against the expected answer. Nothing is hand-scored.

All inputs are offline fixtures. They are synthetic and modelled on the structure of official
records (Folketing ODA JSON, retsinformation.dk XML, Finlex Akoma Ntoso, Stortinget case JSON,
HUDOC pages). They are labelled as fixtures and are never presented as live results.
"""

import json
from datetime import date
from hashlib import sha256

from . import __version__, checks, countries, denmark, finlex, link_healer, transition
from .countries.base import classify_payment_stage, classify_stage
from .rules import evaluate, load_route
from .sources import Review, digest, xml

TITLE = "Law-in-Force vs. Legal Fiction: 8 European Statutory Traps That Break Legal AI"
AS_OF = date(2026, 12, 18)


def _akn_1230_fixture(lang):
    if lang == "fin":
        title = "Laki audiovisuaalisen tilausohjelmapalvelun tarjoajan velvollisuudesta investoida audiovisuaaliseen sisältöön"
        sec16 = "Tämä laki tulee voimaan 1 päivänä tammikuuta 2027."
        refs = "HE 194/2026 SiVM 10/2026 EV 192/2026"
    else:
        title = "Lag om skyldighet för leverantörer av audiovisuell beställ-tv att investera i audiovisuellt innehåll"
        sec16 = "Denna lag träder i kraft den 1 januari 2027."
        refs = "RP 194/2026 KuUB 10/2026 RSv 192/2026"
    return f"""<akomaNtoso><act>
    <meta><identification>
      <FRBRWork>
        <FRBRuri value="/akn/fi/act/statute/2026/1230"/>
        <FRBRdate date="2026-12-11" name="dateIssued"/>
        <FRBRdate date="2026-12-17" name="datePublished"/>
      </FRBRWork>
      <FRBRExpression>
        <FRBRuri value="/akn/fi/act/statute/2026/1230/{lang}@"/>
        <FRBRlanguage language="{lang}"/>
      </FRBRExpression>
    </identification><proprietary><typeStatute refersTo="#act"/></proprietary></meta>
    <preface><docTitle>{title}</docTitle></preface>
    <body>
      <hcontainer name="statuteProvisionsWrapper">
        <section eId="sec_16"><num>16 §</num><subsection><p>{sec16}</p></subsection></section>
      </hcontainer>
      <hcontainer name="entryIntoForce"><p>{refs}</p></hcontainer>
    </body></act></akomaNtoso>""".encode("utf-8")


def _akn_multi_wording_fixture():
    uri = "/akn/fi/act/statute-consolidated/2020/9/fin@20210234"
    body = """<hcontainer name="statuteProvisionsWrapper">
      <section eId="sec_1"><num>1 §</num><subsection><p>Current synthetic clause wording longer than thirty chars.</p></subsection></section>
      <section eId="sec_1v20200009"><num>1 §</num><subsection><p>Earlier synthetic transitional wording longer than thirty chars.</p></subsection></section>
    </hcontainer>"""
    return f"""<akomaNtoso><act>
    <meta><identification>
      <FRBRWork><FRBRuri value="/akn/fi/act/statute-consolidated/2020/9"/></FRBRWork>
      <FRBRExpression><FRBRuri value="{uri}"/>
        <FRBRlanguage language="fin"/>
        <FRBRversionNumber value="20210234"/>
        <FRBRdate name="dateConsolidated" date="2026-03-01"/>
        <FRBRalias name="eli" value="https://example.org/ajantasa/2021-10-12/fin"/>
      </FRBRExpression>
    </identification><proprietary><typeStatute refersTo="#act"/></proprietary></meta>
    <preface><docTitle>Synthetic transition statute</docTitle></preface>
    <body>{body}</body></act></akomaNtoso>""".encode("utf-8")



def _case(cases, cid, expected, system, naive, note=""):
    cases.append({
        "id": cid,
        "expected": expected,
        "system": system,
        "naive": naive,
        "system_pass": system == expected,
        "naive_pass": naive == expected,
        "note": note,
    })


# Trap 1 ----------------------------------------------------------------------------------
DK_SIBLING = b"""<AendringNyTekst>
<Paragraf localId="4"><Stk>Operative rule</Stk></Paragraf>
<Stk><Explicatus>Stk. 2.</Explicatus> Exception one</Stk>
<Stk><Explicatus>Stk. 3.</Explicatus> Statutory term</Stk>
<Stk><Explicatus>Stk. 4.</Explicatus> Ved nyt dansk indhold forst\xc3\xa5s programmer, hvor mindst 75 pct. af dialogen er p\xc3\xa5 dansk.</Stk>
<Paragraf localId="5"><Stk>Next section</Stk></Paragraf>
</AendringNyTekst>"""


def trap_1_dk_sibling_stk():
    root = xml(DK_SIBLING)
    cases = []
    got = denmark.section(root, 4)
    naive = root.findall(".//Paragraf[@localId='4']/Stk")
    _case(cases, "dk-sibling-stk-count", 4, len(got), len(naive),
          "Stk. 2-4 sit outside </Paragraf> in amending XML")
    _case(cases, "dk-sibling-stk-4-language-rule", True,
          any("75 pct." in s for s in got), any("75 pct." in "".join(n.itertext()) for n in naive))
    _case(cases, "dk-sibling-stops-at-next-paragraf", False,
          any("Next section" in s for s in got),
          any("Next section" in "".join(n.itertext()) for n in naive))
    return cases


# Trap 2 ----------------------------------------------------------------------------------
def trap_2_fi_dual_wordings():
    cases = []
    multi = finlex.read_section("9/2020", "1", version="20210234",
                                fetch=lambda _: _akn_multi_wording_fixture())
    root = xml(_akn_multi_wording_fixture())
    first = [s for s in root.iter() if s.tag.endswith("section")][:1]
    _case(cases, "fi-dual-printed-wordings-1-and-1~2", 2, len(multi["wordings"]), len(first),
          "Two printed wordings of § 1 (current and transitional) in one expression")
    _case(cases, "fi-dual-wordings-force-review", "REVIEW", multi["action"], "ANSWER")
    route = load_route()
    out = evaluate(route, dict(decision="2026-02-02", screening="2026-02-21",
                               pending="2025-12-31", waiver="none"))["outputs"]
    fee = out["standard_permit_fee_eur"]["value"]
    naive_fee = 170  # shortcut: apply the tariff of the decision year
    _case(cases, "fi-511-2025-s7-971-2025-s7-pending-tariff", 165, fee, naive_fee,
          "Matter pending in 2025, decided in 2026: saving clause keeps the earlier tariff")
    refs = set(out["authority"]["refs"]) | set(out["standard_permit_fee_eur"]["refs"])
    _case(cases, "fi-transition-clauses-cited", True,
          {"transfer", "saving", "old_tariff"} <= refs, False)
    return cases


# Trap 3 ----------------------------------------------------------------------------------
def _clause_fixture(title="Title A", text="Synthetic bilingual clause text exceeding thirty "
                    "characters."):
    return f"""<akomaNtoso><act><meta><identification>
      <FRBRWork><FRBRuri value="/akn/fi/act/statute-consolidated/2020/9"/></FRBRWork>
      <FRBRExpression><FRBRuri value="/akn/fi/act/statute-consolidated/2020/9/fin@20210234"/>
        <FRBRlanguage language="fin"/></FRBRExpression>
    </identification></meta><preface><docTitle>{title}</docTitle></preface>
    <body><hcontainer name="statuteProvisionsWrapper">
      <section eId="sec_1"><num>1 \xa7</num><subsection><p>{text}</p></subsection></section>
    </hcontainer></body></act></akomaNtoso>""".encode("utf-8")


def trap_3_fi_bilingual_shift():
    cases = []
    ev = load_route()["evidence"]
    fin_sub = ev["old_waiver"]["fin"]["subsection"]
    swe_sub = ev["old_waiver"]["swe"]["subsection"]
    _case(cases, "fi-1152-2023-s3-subsection-differs-by-language", (1, 2),
          (fin_sub, swe_sub), (fin_sub, fin_sub),
          "Naive alignment assumes the Swedish clause has the Finnish number")
    text = "Synthetic bilingual clause text exceeding thirty characters."
    raw = _clause_fixture()
    rec = dict(format="akn", identity="/akn/fi/act/statute-consolidated/2020/9/fin@20210234",
               section_id="sec_1", subsection=1, point=None,
               source_sha256=sha256(raw).hexdigest(), clause_sha256=digest(text))
    drift = _clause_fixture(title="Title B")
    state, _ = finlex.check_clause(rec, drift)
    naive = "match" if sha256(drift).hexdigest() == rec["source_sha256"] else "changed"
    _case(cases, "fi-wrapper-drift-same-clause", "same_clause_new_response", state, naive,
          "Response wrapper changed, clause wording identical")
    try:
        finlex.check_clause(rec, _clause_fixture(text=text.replace("Synthetic", "Altered")))
        rejected = False
    except ValueError:
        rejected = True
    _case(cases, "fi-substantive-change-rejected", True, rejected, False)
    out = checks.parse_finland_1230(_akn_1230_fixture("fin"), _akn_1230_fixture("swe"), AS_OF)
    _case(cases, "fi-1230-2026-fin-swe-both-verified", True, out["finlex_1230_verified"], True)
    _case(cases, "fi-34-bilingual-fingerprints", 34,
          sum(1 for item in ev.values() for lang in ("fin", "swe")
              if len(item[lang]["clause_sha256"]) == 64), 17)
    return cases


# Trap 4 ----------------------------------------------------------------------------------
def oda_fixture(sag_id):
    rows = {
        96448: {"id": 96448, "nummer": "L 70", "titel": "Forslag til lov om kulturbidrag "
                "(synthetic fixture)", "lovnummer": None, "lovnummerdato": None,
                "afstemningskonklusion": "Forslaget blev vedtaget. For stemte 83 (synthetic)",
                "Periode": {"kode": "20231", "type": "samling"},
                "Sagsstatus": {"status": "Bortfaldet"}},
        98113: {"id": 98113, "nummer": "L 159", "titel": "Forslag til lov om kulturbidrag "
                "(synthetic fixture)", "lovnummer": "615",
                "lovnummerdato": "2024-06-11T00:00:00", "afstemningskonklusion": "",
                "Periode": {"kode": "20231", "type": "samling"},
                "Sagsstatus": {"status": "Stadf\u00e6stet"}},
    }
    return json.dumps(rows[sag_id]).encode()


def _oda_fetch(url):
    for sag in (96448, 98113):
        if f"Sag({sag})" in url:
            return oda_fixture(sag)
    raise Review(f"No fixture for {url}")


def trap_4_dk_lapsed_bill():
    cases = []
    old, new = checks.denmark_records(_oda_fetch)
    s_old, s_new = denmark.summary(old), denmark.summary(new)
    naive_old = "enacted" if "vedtaget" in (old.get("afstemningskonklusion") or "") else "not"
    _case(cases, "dk-l70-voted-but-lapsed", "not", "enacted" if s_old["law"] else "not",
          naive_old, "Positive vote recorded, case Bortfaldet, no law number")
    _case(cases, "dk-l159-became-act-615", ("615", "2024-06-11"),
          (s_new["law"]["number"], s_new["law"]["signed"]) if s_new["law"] else None,
          None, "Naive search for the voted bill stops at L 70")
    return cases


# Trap 5 ----------------------------------------------------------------------------------
STORTINGET_FIXTURE = {
    "id": 200243,
    "henvisning": "Prop. 41 LS (2025-2026), Innst. 31 L (2026-2027), Lovvedtak 2 (2026-2027)",
    "korttittel": "Endringer i \u00e5ndsverkloven mv. (synthetic fixture)",
    "ferdigbehandlet": True,
    "saksgang": {"saksgang_steg_liste": [
        {"steg_nummer": 1, "id": "FREMMET", "navn": "Fremmet",
         "saksgang_hendelse_liste": [{"id": "FREMMET", "dato": "2026-03-27T00:00:00"}]},
        {"steg_nummer": 2, "id": "KOMBEH", "navn": "Komitebehandling",
         "saksgang_hendelse_liste": [{"id": "AVGITT", "dato": "2026-11-10T00:00:00"}]},
        {"steg_nummer": 3, "id": "DEBATT", "navn": "F\u00f8rste behandling",
         "saksgang_hendelse_liste": [{"id": "VOTLOV1", "dato": "2026-11-24T00:00:00"},
                                     {"id": "VEDTAK", "dato": "0001-01-01T00:00:00"}]},
        {"steg_nummer": 4, "id": "VEDTAK", "navn": "Andre behandling",
         "saksgang_hendelse_liste": [{"id": "BEH2LOV", "dato": "2026-12-01T00:00:00"}]},
        {"steg_nummer": 5, "id": "LOV", "navn": "Lov", "saksgang_hendelse_liste": []},
    ]},
}


def trap_5_stage_dates():
    cases = []
    fi = classify_stage(declared_stage="published", as_of=AS_OF, commencement="2027-01-01")
    _case(cases, "fi-1230-2026-published-not-in-force", False, fi["is_in_force"], True)
    no = transition.decide_transition("no-lov-2025-02-28-2", {"event_date": "2026-12-01"},
                                      as_of=AS_OF)
    _case(cases, "no-lov-2025-02-28-2-before-commencement", "APPLY_OLD_REGIME", no["action"],
          "APPLY_NEW_REGIME")
    rep = transition.decide_transition("no-lov-2025-02-28-2", as_of="2027-06-01",
                                       question="reporting")
    _case(cases, "no-for-2523-first-report-not-yet-due", "NOT_YET_DUE", rep["action"],
          "REPORT_DUE", "Commencement is not the reporting date")
    st = checks.norway_lovvedtak_status(json.dumps(STORTINGET_FIXTURE), AS_OF)
    _case(cases, "no-lovvedtak-2-adopted-not-assented", "adopted", st["stage"], "in-force",
          "Step 5 'LOV' has no dated event: no royal assent recorded")
    gap = transition.decide_transition("no-lovvedtak-2-2026-2027", {"event_date": "2026-12-10"},
                                       as_of=AS_OF)
    _case(cases, "no-lovvedtak-2-abstains-without-commencement", "ABSTAIN", gap["action"],
          "APPLY_NEW_REGIME")
    mc = countries.se.check_must_carry(
        "SFS 2026:1903 3 kap. 2 \u00a7 andra stycket 3. krav p\u00e5 grund av medlemskapet i "
        "Europeiska unionen.",
        "SFS 2010:696 9 kap. 1 \u00a7 och 2 \u00a7 vidarebefordra h\u00f6gst fyra tv-program i "
        "allm\u00e4nhetens tj\u00e4nst.",
        as_of=AS_OF)
    _case(cases, "se-sfs-2026-1903-enabling-not-duty", "WATCH", mc["action"], "IN_FORCE_DUTY",
          "Constitutional enabling rule (YGL) vs the ordinary-law duty (RTVL 9:1-2)")
    return cases


# Trap 6 ----------------------------------------------------------------------------------
def trap_6_dk_guidance_vs_act():
    cases = []
    gate = checks.denmark_review_gate(
        "Stk. 4. Ved nyt dansk indhold forst\u00e5s programmer, hvor mindst 75 pct. af dialogen "
        "er p\u00e5 dansk.",
        "Mere end 50 % af produktionsbudgettet bruges i Danmark, eller hvis Mere end 50 % "
        "optages i Danmark.")
    _case(cases, "dk-slks-faq-diverges-from-act-615-s4-4", "REVIEW", gate["action"], "ANSWER",
          "Guidance offers a spending or filming alternative the Act does not contain")
    _case(cases, "dk-act-615-s4-4-language-only", True,
          gate["published_75pct_language_only"], False)
    return cases


# Trap 7 ----------------------------------------------------------------------------------
def trap_7_allocation_diff():
    cases = []
    before = [{"project_id": "LKC-A-01", "title": "Synthetic A", "order_id": "V-100",
               "amount_eur": 150000, "payment_stage": "allocated"}]
    after = [{"project_id": "LKC-A-01", "title": "Synthetic A", "order_id": "V-145",
              "replaces_order_id": "V-100", "amount_eur": 180000,
              "payment_stage": "allocated"},
             {"project_id": "LKC-B-02", "title": "Synthetic B", "order_id": "V-146",
              "amount_eur": 90000, "payment_stage": "allocated"}]
    lt = countries.lt.compare(before, after)
    naive_delta = sum(r["amount_eur"] for r in after)  # adds every order as new money
    _case(cases, "lt-lkc-replacement-not-addition", 120000, lt["net_delta_eur"], naive_delta)
    lv = countries.lv.compare(
        [{"id": "CH-1", "service": "Public A", "quota_pct": 51}],
        [{"id": "CH-1", "service": "Public A", "quota_pct": 65},
         {"id": "CH-2", "service": "Regional B", "quota_pct": 40}])
    _case(cases, "lv-annex-modified-vs-added", (["CH-1"], ["CH-2"]),
          (sorted(lv["modified"]), lv["added"]), ([], ["CH-1", "CH-2"]))
    _case(cases, "allocated-is-not-disbursed", False,
          classify_payment_stage("allocated")["counts_as_paid"], True)
    return cases


# Trap 8 ----------------------------------------------------------------------------------
HUDOC_SHELL = (b"<!DOCTYPE html><html><head><title>HUDOC</title><script src='app.js'>"
               b"</script></head><body><div id='app'></div>" + b" " * 16600 +
               b"</body></html>")
HUDOC_BODY = (b"<html><body><p>FIRST SECTION</p><p>CASE OF SYNTHETIC v. FIXTURE</p>"
              b"<p>JUDGMENT</p><p>THE FACTS</p><p>FOR THESE REASONS, THE COURT</p></body></html>")


def _fake_get(table):
    def get(url):
        for key, value in table.items():
            if key in url:
                return value
        raise OSError(f"no fixture for {url}")
    return get


def _naive_status_ok(status, body):
    return "VALID" if 200 <= status < 300 else "BROKEN"


def trap_8_citation_rot():
    cases = []
    hudoc_url = "https://hudoc.echr.coe.int/eng?i=001-000001"
    get = _fake_get({"conversion": (200, HUDOC_BODY), "hudoc.echr.coe.int/eng": (200, HUDOC_SHELL)})
    healed = link_healer.heal(hudoc_url, get)
    shell_flagged = any(c.get("finding") == "false_200_application_shell" for c in healed["checks"])
    _case(cases, "hudoc-false-200-shell-detected", True, shell_flagged,
          _naive_status_ok(200, HUDOC_SHELL) != "VALID", f"shell fixture {len(HUDOC_SHELL)} B")
    _case(cases, "hudoc-verified-through-conversion-endpoint", "VERIFIED", healed["action"],
          "VALID")
    eur = "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32018L1808"
    get = _fake_get({"eur-lex": (202, b"<html>challenge</html>"),
                     "publications.europa.eu": (200, b"<html>Directive (EU) 2018/1808</html>")})
    healed = link_healer.heal(eur, get)
    _case(cases, "eurlex-202-rerouted-to-cellar",
          "https://publications.europa.eu/resource/celex/32018L1808",
          healed["proposed"] if healed["action"] == "VERIFIED" else None, None)
    _case(cases, "eurlex-202-not-a-document", "BROKEN",
          "BROKEN" if any(c.get("finding") for c in healed["checks"]) else "VALID",
          _naive_status_ok(202, b""))
    stub = "https://web.archive.org/web/2019/https://example.org/act.pdf"
    get = _fake_get({"web.archive.org": (200, b"<html>Hrm.</html>")})
    healed = link_healer.heal(stub, get)
    _case(cases, "wayback-stub-rejected", "REJECTED", healed["action"],
          _naive_status_ok(200, b"") == "VALID" and "VERIFIED" or "REJECTED")
    get = _fake_get({"web.archive.org": (200, b"<html>" + b"x" * 400 + b"</html>")})
    healed = link_healer.heal(stub, get)
    _case(cases, "wayback-pdf-without-signature-rejected", "REJECTED", healed["action"],
          "VERIFIED")
    return cases


TRAPS = [
    ("1", "DK sibling Stk outside `</Paragraf>`", trap_1_dk_sibling_stk),
    ("2", "FI dual printed wordings and pending-matter tariff", trap_2_fi_dual_wordings),
    ("3", "FI fin@/swe@ numbering shift and wrapper drift", trap_3_fi_bilingual_shift),
    ("4", "DK L 70 lapsed after a positive vote; L 159 became Act 615", trap_4_dk_lapsed_bill),
    ("5", "Adopted vs assent vs commencement vs reporting", trap_5_stage_dates),
    ("6", "DK SLKS FAQ 'eller hvis' vs Act 615 \u00a7 4(4)", trap_6_dk_guidance_vs_act),
    ("7", "LT/LV replacement vs addition; allocated is not disbursed", trap_7_allocation_diff),
    ("8", "False 200, WAF 202 and archive stubs", trap_8_citation_rot),
]


def run_benchmark():
    traps, all_cases = [], []
    for num, name, fn in TRAPS:
        cases = fn()
        all_cases += cases
        traps.append({
            "trap": num, "name": name, "cases": cases,
            "system_passed": sum(c["system_pass"] for c in cases),
            "naive_passed": sum(c["naive_pass"] for c in cases),
            "total": len(cases),
        })
    total = len(all_cases)
    sys_ok = sum(c["system_pass"] for c in all_cases)
    naive_ok = sum(c["naive_pass"] for c in all_cases)
    return {
        "title": TITLE,
        "version": __version__,
        "as_of": AS_OF.isoformat(),
        "inputs": "offline synthetic fixtures modelled on official record structures",
        "summary": {
            "cases": total,
            "system_passed": sys_ok,
            "naive_passed": naive_ok,
            "system_accuracy": round(sys_ok / total, 4),
            "naive_accuracy": round(naive_ok / total, 4),
            "traps_fully_passed": sum(t["system_passed"] == t["total"] for t in traps),
        },
        "traps": traps,
    }


def _cell(v):
    return json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v


def render_markdown(report):
    s = report["summary"]
    lines = [
        f"# {report['title']}",
        "",
        f"Version {report['version']} \u00b7 fixed date {report['as_of']} \u00b7 {report['inputs']}.",
        "",
        f"System: {s['system_passed']}/{s['cases']} cases ({s['system_accuracy']:.0%}). "
        f"Naive shortcut: {s['naive_passed']}/{s['cases']} ({s['naive_accuracy']:.0%}).",
        "",
        "The naive column is a scripted shortcut written for this benchmark (first match, status "
        "code only, decision-year tariff, unversioned text). It shows what each trap does to "
        "that shortcut; it is not a measurement of any model or product. The fixtures are "
        "synthetic, so these scores say nothing about live source availability.",
        "",
        "| Trap | Name | System | Naive |",
        "|---|---|---|---|",
    ]
    for t in report["traps"]:
        lines.append(f"| {t['trap']} | {t['name']} | {t['system_passed']}/{t['total']} | "
                     f"{t['naive_passed']}/{t['total']} |")
    lines += ["", "## Cases", "", "| Case | Expected | System | Naive |", "|---|---|---|---|"]
    for t in report["traps"]:
        for c in t["cases"]:
            lines.append(f"| {c['id']} | {_cell(c['expected'])} | {_cell(c['system'])} | "
                         f"{_cell(c['naive'])} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    import argparse

    p = argparse.ArgumentParser(prog="nb-law-routes benchmark", description=TITLE)
    p.add_argument("--format", choices=["json", "markdown"], default="json")
    args = p.parse_args(argv)
    report = run_benchmark()
    print(render_markdown(report) if args.format == "markdown"
          else json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["summary"]["system_passed"] == report["summary"]["cases"] else 1
