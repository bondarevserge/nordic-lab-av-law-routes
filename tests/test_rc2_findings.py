"""Offline tests for the findings checked against official texts for 0.3.0.

Fixture wording is copied from the official texts read on 18 December 2026:
Finlex AKN 1230/2026 (fin, swe), Lovdata LOV-2025-02-28-2, FOR-2026-11-27-2510 and
FOR-2026-11-27-2523, Saeima LIVS 1454/Lp14 and 1133/Lm14. Fixtures are short extracts,
not full pages, so the Norwegian checks run with guarded=False.
"""

import unittest
from datetime import date

from nb_law_routes import __version__, checks, lineage
from nb_law_routes.countries import lv
from nb_law_routes.sources import Review

FI_S1_FIN = (
    "Tällä lailla pannaan täytäntöön audiovisuaalisten mediapalvelujen tarjoamista koskevien "
    "jäsenvaltioiden tiettyjen lakien, asetusten ja hallinnollisten määräysten "
    "yhteensovittamisesta annetun direktiivin 2010/13/EU (audiovisuaalisia mediapalveluja "
    "koskeva direktiivi) muuttamisesta vaihtuvien markkinarealiteettien vuoksi annetun "
    "Euroopan parlamentin ja neuvoston direktiivin (EU) 2018/1808 13 artiklan 2 kohta."
)
FI_S4_FIN = (
    "Jos tilausohjelmapalvelun tarjoaja investoi tilikauden aikana enemmän kuin 3 §:n 1 "
    "momentissa edellytetään, ylittävä osuus voidaan ottaa huomioon seuraavan tilikauden "
    "velvollisuutta täytettäessä siltä osin kuin investointi kohdistuu uuden audiovisuaalisen "
    "sisällön tuotantoon tai yhteistuotantoon."
)
FI_S1_SWE = (
    "Genom denna lag genomförs artikel 13.2 i Europaparlamentets och rådets direktiv "
    "(EU) 2018/1808 om ändring av direktiv 2010/13/EU."
)


def _fi_xml(lang, with_basis=True):
    if lang == "fin":
        title = ("Laki audiovisuaalisen tilausohjelmapalvelun tarjoajan velvollisuudesta "
                 "investoida audiovisuaaliseen sisältöön")
        sec1 = FI_S1_FIN if with_basis else "Tässä laissa säädetään."
        sec4 = FI_S4_FIN if with_basis else "Ehdot."
        sec16 = "Tämä laki tulee voimaan 1 päivänä tammikuuta 2027."
        refs = "HE 194/2026 SiVM 10/2026 EV 192/2026"
    else:
        title = ("Lag om skyldighet för leverantörer av audiovisuell beställ-tv att "
                 "investera i audiovisuellt innehåll")
        sec1 = FI_S1_SWE if with_basis else "I denna lag föreskrivs."
        sec4 = "Villkor."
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
        <section eId="sec_1"><num>1 §</num><subsection><p>{sec1}</p></subsection></section>
        <section eId="sec_4"><num>4 §</num><subsection><p>{sec4}</p></subsection></section>
        <section eId="sec_16"><num>16 §</num><subsection><p>{sec16}</p></subsection></section>
      </hcontainer>
      <hcontainer name="entryIntoForce"><p>{refs}</p></hcontainer>
    </body></act></akomaNtoso>""".encode("utf-8")


NO_ACT = (
    "LOV-2025-02-28-2 Lov om endringer i kringkastingsloven mv. "
    "Ny § 2-22 skal lyde: § 2-22. Plikt til å investere i norskspråklige audiovisuelle verk "
    "(investeringsplikt) Tilbydere av audiovisuelle bestillingstjenester plikter å investere "
    "direkte i norske audiovisuelle verk et beløp som tilsvarer minst 4 pst. av årlig "
    "omsetning. Dersom en tilbyder av audiovisuelle bestillingstjenester investerer mer i et "
    "regnskapsår enn forpliktelsen som følger av første ledd, vil den overskytende "
    "investeringen kunne regnes inn i ett eller begge av de to påfølgende regnskapsårene. "
    "Ny § 2-23 skal lyde: § 2-23. Krav til direkte investeringer og norske audiovisuelle verk"
)
NO_ORDER = (
    "FOR-2026-11-27-2510 Delt ikraftsetting av lov 28. februar 2025 nr. 2 (LOV-2025-02-28-2). "
    "Følgende trer i kraft 1. januar 2027: Endringsloven del I (kringkastingsloven) ny "
    "§§ 2-22 og 2-23 . Endringsloven del VI (film- og videogramlova) oppheving av § 3 andre ledd."
)
NO_REPORTING = (
    "FOR-2026-11-27-2523 EØS-henvisninger: EØS-avtalen vedlegg XI nr. 5p (direktiv "
    "(EU) 2018/1808). § 2-9. Rapportering om omsetning ... Rapporten skal sendes digitalt til "
    "Medietilsynet. § 2-10. Rapportering om investeringer mv. Tilbydere ... skal senest "
    "1. september 2028 og deretter hvert år sende Medietilsynet en rapport. Rapporten skal "
    "sendes digitalt til Medietilsynet på løsninger som tilsynet fastsetter. Dersom "
    "investeringsplikten ikke er oppfylt i et regnskapsår, kan Medietilsynet pålegge "
    "tilbyderen å foreta investeringer tilsvarende det manglende beløpet i påfølgende "
    "regnskapsår. II Forskriften trer i kraft 1. januar 2027."
)


class FinlandFindings(unittest.TestCase):
    def test_eu_basis_section_4_review_and_committee(self):
        out = checks.parse_finland_1230(_fi_xml("fin"), _fi_xml("swe"), date(2026, 12, 18))
        self.assertTrue(out["eu_basis"]["found_fin"])
        self.assertTrue(out["eu_basis"]["found_swe"])
        self.assertEqual(out["eu_basis"]["article"], "Article 13(2)")
        self.assertEqual(out["section_4"]["action"], "REVIEW")
        self.assertTrue(out["section_4"]["carry_forward_next_year_only"])
        self.assertIn("Traficom", out["section_4"]["decided_by"])
        self.assertEqual(out["parliamentary_trail"]["committee_report"],
                         "SiVM 10/2026 vp / KuUB 10/2026 rd")
        self.assertIn("decisionId=7880", out["presidential_confirmation"]["decision_source"])
        self.assertEqual(out["action"], "WATCH")

    def test_eu_basis_absent_does_not_fail_the_stage_check(self):
        out = checks.parse_finland_1230(_fi_xml("fin", False), _fi_xml("swe", False),
                                        date(2027, 1, 2))
        self.assertFalse(out["eu_basis"]["found_fin"])
        self.assertFalse(out["eu_basis"]["found_swe"])
        self.assertIsNone(out["section_4"]["carry_forward_next_year_only"])
        self.assertEqual(out["action"], "RECHECK_CURRENT_TEXT")


class NorwayFindings(unittest.TestCase):
    def test_two_year_carry_forward_and_release_divergence(self):
        out = checks.parse_norway_investment(NO_ACT, NO_ORDER, NO_REPORTING, "2026-12-18",
                                             guarded=False)
        cf = out["carry_forward"]
        self.assertEqual(cf["window_following_financial_years"], 2)
        self.assertIn("påfølgende år", cf["press_release"]["wording"])
        self.assertIsNotNone(cf["shortfall_rule"])
        self.assertTrue(out["eea_reference_in_reporting_regulation"])
        self.assertIn("kringkastingsloven", out["amends"])
        self.assertTrue(any("Cite the statute" in r for r in out["review"]))
        self.assertEqual(out["action"], "WATCH")
        self.assertFalse(out["fingerprints_checked"])

    def test_changed_carry_forward_wording_is_flagged(self):
        altered = NO_ACT.replace("ett eller begge av de to påfølgende regnskapsårene",
                                 "det påfølgende regnskapsåret")
        out = checks.parse_norway_investment(altered, NO_ORDER, NO_REPORTING, "2027-01-01",
                                             guarded=False)
        self.assertIsNone(out["carry_forward"]["window_following_financial_years"])
        self.assertTrue(any("not found" in r for r in out["review"]))
        self.assertEqual(out["action"], "RECHECK_CURRENT_TEXT")

    def test_guarded_mode_refuses_unreviewed_passages(self):
        with self.assertRaises(Review):
            checks.parse_norway_investment(NO_ACT, NO_ORDER, NO_REPORTING, "2026-12-18")

    def test_missing_report_date_fails_closed(self):
        broken = NO_REPORTING.replace("1. september 2028", "1. september 2029")
        with self.assertRaises(Review):
            checks.parse_norway_investment(NO_ACT, NO_ORDER, broken, "2026-12-18",
                                           guarded=False)


class LineageFindings(unittest.TestCase):
    def test_eu_dates_unchanged_and_text_check_recorded(self):
        expected = {
            "32018L1808": ("deadline", "2020-09-19", "Article 2(1)"),
            "32019L0789": ("deadline", "2021-06-07", "Article 12(1)"),
            "32019L0790": ("deadline", "2021-06-07", "Article 29(1)"),
            "32019L0882": ("deadline", "2022-06-28", "Article 31(1)"),
            "32024R1083": ("application", "2025-08-08", "Article 29"),
        }
        for celex, (key, day, art) in expected.items():
            self.assertEqual(lineage.ACTS[celex][key]["date"], day)
            self.assertEqual(lineage.ACTS[celex][key]["article"], art)
        self.assertEqual(lineage.ACTS["32019L0882"]["application"]["date"], "2025-06-28")
        out = lineage.lineage("32018L1808", as_of="2026-12-18")
        self.assertEqual(out["text_check"]["read_on"], "2026-12-18")

    def test_emfa_staggered_dates(self):
        st = lineage.ACTS["32024R1083"]["application"]["staggered"]
        self.assertEqual([s["from"] for s in st],
                         ["2024-11-08", "2025-02-08", "2025-05-08", "2027-05-08"])
        self.assertEqual(st[-1]["provisions"], "Article 20")

    def test_finland_and_norway_links_now_cite_primary_records(self):
        rows = {m["country"]: m for m in lineage.MEASURES if m["celex"] == "32018L1808"}
        self.assertIn("§ 1", rows["FI"]["eu_link"])
        self.assertNotIn("UNVERIFIED", rows["FI"]["eu_link"])
        self.assertIn("vedlegg XI nr. 5p", rows["NO"]["eu_link"])
        self.assertIn("kringkastingsloven", rows["NO"]["measure"])
        self.assertNotIn("UNVERIFIED", rows["NO"]["relation"])


class LatviaFindings(unittest.TestCase):
    def test_recorded_bill_needs_three_readings(self):
        out = lv.saeima_1454_lp14(as_of="2026-12-18")
        self.assertEqual(out["urgency"], "revoked")
        self.assertEqual(out["urgency_source"], "1133/Lm14")
        self.assertEqual(out["readings_needed"], 3)
        self.assertEqual(out["readings_done"], 2)
        self.assertEqual(out["stage"], "tabled")
        self.assertIn("1133/Lm14", out["warnings"][0])
        self.assertIn("0A55B7056D852697C2258E35003ADF46", out["next"])
        self.assertNotIn("UNVERIFIED – NEEDS LIVE HTTP CHECK", out["next"])

    def test_before_revocation_no_urgency_is_recorded(self):
        out = lv.saeima_1454_lp14(as_of="2026-10-07")
        self.assertEqual(out["urgency"], "none")
        self.assertEqual(out["readings_done"], 1)


class VersionTest(unittest.TestCase):
    def test_version(self):
        self.assertEqual(__version__, "0.3.0")


if __name__ == "__main__":
    unittest.main()


class Rc2LikumiShapes(unittest.TestCase):
    """Shapes seen on likumi.lv 214039 (read 2026-12-18 via a web reader, copy dated
    2026-11-22): '1.pants.' with no space, superscript article numbers, cross-references
    such as '21.¹ pantu' and 'Sk. Pārejas noteikumu 40. punktu' inside the body."""

    PAGE = (
        "<html><head><title>Elektronisko plašsaziņas līdzekļu likums</title></head><body>"
        "<p><b>1.pants. Likumā lietotie termini</b> Likumā ir lietoti šādi termini. "
        "(Sk. Pārejas noteikumu 40. punktu)</p>"
        "<p><b>21.<sup>3</sup> pants.</b> Padome var nepiemērot šā likuma 21. ¹ pantu.</p>"
        "<p><b>23. ⁵ pants.</b> Teksts.</p>"
        "<p><b>76. pants.</b> Teksts.</p>"
        "<p>Pārejas noteikumi</p><p>1. Punkts.</p>"
        "<p>Statuss: Spēkā esošs</p><p>Pieņemts: 12.07.2010.</p></body></html>"
    )

    def test_article_numbers(self):
        from nb_law_routes.countries import lv
        out = lv.parse_likumi_html(self.PAGE)
        self.assertEqual([a["number"] for a in out["articles"]], ["1", "21^3", "23^5", "76"])
        self.assertEqual(out["action"], "PARSED")
        self.assertEqual(out["metadata"]["adopted_iso"], "2010-07-12")
        self.assertIn("1. Punkts.", out["transitional_provisions"])


class Rc2Sweden(unittest.TestCase):
    def test_sfs_2026_1903_seed(self):
        from nb_law_routes.countries import se
        rec = se.SEED_INSTRUMENTS["SFS 2026:1903"]
        self.assertEqual(rec["commencement"], "2027-01-01")
        self.assertEqual(rec["issued"], "2026-11-19")
        self.assertIn("rskr. 2026/27:12", rec["preparatory_works"])

    def test_lineage_link_verified(self):
        from nb_law_routes import lineage
        out = lineage.lineage("32019L0882", as_of="2026-12-18", countries=["SE"])
        m = out["countries"]["SE"]["measures"][0]
        self.assertIn("2019/882", m["eu_link"])
        self.assertNotIn("UNVERIFIED", m["eu_link"])


class Rc2FrenchAndNorway(unittest.TestCase):
    def test_french_titles_follow_eurlex(self):
        from nb_law_routes import lineage as L
        self.assertIn("fr", L.TEXT_CHECK["languages_checked"])
        self.assertIn("et les droits voisins", L.ACTS["32019L0790"]["short_fr"])
        self.assertIn("liberté des médias", L.ACTS["32024R1083"]["short_fr"])
        self.assertNotIn("Câble et satellite", L.ACTS["32019L0789"]["short_fr"])
        self.assertEqual(L.ACTS["32019L0882"]["application"]["fr"], "28 juin 2025")

    def test_norway_trail_and_verified_adoption_date(self):
        from nb_law_routes import lineage as L
        out = L.lineage("32019L0789", as_of="2026-12-18", countries=["NO"])
        m = out["countries"]["NO"]["measures"][0]
        self.assertIn("Lovvedtak 2 (2026-2027)", m["trail"])
        self.assertIn("BEH2LOV", m["note"])
        self.assertNotIn("UNVERIFIED", m["note"])


class MacLiveHtmlShapes(unittest.TestCase):
    def test_riksdagen_bold_andrad_space_before_colon(self):
        from nb_law_routes.countries import se
        html = (
            "<html><body><b>Ändrad</b>: t.o.m. SFS 2026:1903"
            '<a name="K3P2"></a>textning, tolkning och uppläst text</body></html>'
        )
        parsed = se.parse_sfs_html(html)
        self.assertEqual(parsed["amended_up_to"], "2026:1903")

    def test_likumi_single_div_concatenated_passport(self):
        from nb_law_routes.countries import lv
        html = (
            "<html><head><title>Elektronisko plašsaziņas līdzekļu likums | LIKUMI.LV</title></head>"
            "<body><div>Izdevējs: SaeimaVeids: likumsPieņemts: 12.07.2010."
            "Stājas spēkā: 11.08.2010.Tēma: Mediji, reklāma"
            "Publicēts: Latvijas Vēstnesis, 118, 28.07.2010.Statuss: Spēkā esošs</div>"
            "<p>1.pants. Termini Teksts.</p></body></html>"
        )
        out = lv.parse_likumi_html(html)
        self.assertEqual(out["metadata"]["adopted"], "12.07.2010.")
        self.assertEqual(out["metadata"]["in_force_from"], "11.08.2010.")
        self.assertEqual(out["metadata"]["in_force_from_iso"], "2010-08-11")
        self.assertIn("Latvijas Vēstnesis, 118", out["metadata"]["published"])

    def test_cellar_uppercase_heading_verified(self):
        from nb_law_routes import lineage as L
        raw = (
            b"<html><body><h1>REGULATION (EU) 2024/1083 OF THE EUROPEAN PARLIAMENT</h1>"
            b"<p>It shall apply from 8 August 2025.</p></body></html>"
        )
        res = L.check_cellar_text("32024R1083", raw, "en")
        self.assertEqual(res["action"], "VERIFIED")
        self.assertTrue(res["found"]["identity"])
