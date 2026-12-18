"""Offline tests for solidified DK, FI (1230/2026), and NO (Lovvedtak 2 §57(4)) checks."""

import json
import unittest
from contextlib import redirect_stdout
from datetime import date
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from nb_law_routes import checks, cli, sources
from nb_law_routes.sources import Review


def _fi_1230_xml(lang):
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


NO_LOVVEDTAK_2_SNIPPET = (
    "§ 57 fjerde ledd: Dersom et kringkastingsforetak overfører sine programbærende signaler "
    "til en signaldistributør uten at allmennheten får tilgang til dem, og bare signaldistributøren "
    "overfører signalene til allmennheten, skal kringkastingsforetaket og signaldistributøren "
    "anses for å delta i én enkelt overføring til allmennheten. Videresendingsreglene i tredje "
    "ledd første og andre punktum, jf. andre ledd andre punktum, gjelder tilsvarende. "
    "Nåværende fjerde og femte ledd blir femte og nytt sjette ledd."
)


class NordicSolidificationTests(unittest.TestCase):
    def test_finland_1230_reconciles_decision_7880_and_ev_192(self):
        out = checks.parse_finland_1230(
            _fi_1230_xml("fin"), _fi_1230_xml("swe"), date(2026, 12, 17)
        )
        self.assertTrue(out["finlex_1230_verified"])
        self.assertFalse(out["unresolved_check"])
        self.assertEqual(out["presidential_confirmation"]["decision"], "Decision 7880")
        self.assertEqual(out["presidential_confirmation"]["date"], "2026-12-11")
        self.assertEqual(out["published_date"], "2026-12-17")
        self.assertEqual(out["commencement_date"], "2027-01-01")
        self.assertIn("EV 192/2026", out["parliamentary_trail"]["parliament_reply"])
        self.assertEqual(out["stage"]["effective_stage"], "published")
        self.assertFalse(out["stage"]["is_in_force"])
        self.assertEqual(out["action"], "WATCH")

        at_start = checks.parse_finland_1230(
            _fi_1230_xml("fin"), _fi_1230_xml("swe"), date(2027, 1, 1)
        )
        self.assertEqual(at_start["action"], "RECHECK_CURRENT_TEXT")
        self.assertTrue(at_start["stage"]["is_in_force"])

    def test_finland_1230_unresolved_flag_on_fetch_failure(self):
        def boom(_url):
            raise OSError("Simulated offline Finlex failure")

        out = checks.finland_investment_act(boom, date(2026, 12, 17))
        self.assertEqual(out["action"], "REVIEW")
        self.assertFalse(out["finlex_1230_verified"])
        self.assertTrue(out["unresolved_check"])
        self.assertEqual(out["presidential_confirmation"]["decision"], "Decision 7880")
        self.assertEqual(out["parliamentary_trail"]["parliament_reply"], "EV 192/2026 vp")

    def test_norway_lovvedtak_2_pure_direct_injection(self):
        out = checks.parse_norway_lovvedtak_2(NO_LOVVEDTAK_2_SNIPPET, date(2026, 12, 17))
        self.assertEqual(out["instrument"], "Lovvedtak 2 (2026-2027)")
        self.assertEqual(out["section"], "§ 57(4)")
        self.assertEqual(out["stage"]["effective_stage"], "adopted")
        self.assertFalse(out["stage"]["is_in_force"])
        self.assertEqual(out["action"], "WATCH")
        self.assertTrue(all(out["elements"].values()))
        self.assertEqual(len(out["clause_sha256"]), 64)

    def test_norway_lovvedtak_2_fails_closed_when_clause_incomplete(self):
        with self.assertRaises(Review):
            checks.parse_norway_lovvedtak_2("§ 57 unrelated wording only.", date(2026, 12, 17))

    def test_denmark_act_615_vs_slks_faq_review_gate(self):
        out = checks.denmark_review_gate(
            "Stk. 4. Mindst 75 pct. af dialogen er på dansk.",
            "Mere end 50 % af produktionsbudgettet bruges i Danmark, eller hvis Mere end 50 % optages i Danmark.",
        )
        self.assertEqual(out["action"], "REVIEW")
        self.assertTrue(out["diverges"])
        self.assertTrue(out["published_75pct_language_only"])
        self.assertTrue(out["guidance_has_spending_or_filming_alternative"])

    def test_cli_urls_command_offline(self):
        stream = StringIO()
        with (
            redirect_stdout(stream),
            patch.object(sources.Sources, "__call__", side_effect=AssertionError("Unexpected network")),
        ):
            code = cli.main(["urls", "se", "--id", "2026:1903"])
        self.assertEqual(code, 0)
        payload = json.loads(stream.getvalue())
        self.assertEqual(payload["country"], "SE")
        self.assertEqual(
            payload["urls"]["gazette_pdf"], "https://www.svenskforfattningssamling.se/sites/default/files/sfs/2026-11/SFS2026-1903.pdf"
        )

    def test_release_hygiene_no_license_or_private_pdfs_staged(self):
        root = Path(__file__).resolve().parent.parent
        self.assertTrue((root / "LICENSE").exists())
        self.assertFalse((root / "LICENSE-MIT.draft.txt").exists())
        self.assertEqual(list(root.rglob("*.pdf")), [])


if __name__ == "__main__":
    unittest.main()
