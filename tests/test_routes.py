"""Offline behavioural checks. Synthetic data only. Use the CLI for live verification."""

import json
import unittest
from datetime import date
from unittest.mock import patch

from avlaw_routes import checks
from avlaw_routes import denmark as dk
from avlaw_routes.sources import Review, digest, xml


def example(**changes):
    row = {
        "nummer": "L 70",
        "Periode": {"kode": "20231", "type": "samling"},
        "Sagsstatus": {"status": "Bortfaldet"},
        "id": 99,
        "titel": "Synthetic title",
        "afstemningskonklusion": "Forslaget blev vedtaget.",
        "lovnummer": None,
        "lovnummerdato": None,
    }
    return dict(row, **changes)


def payload(*rows, **extra):
    return lambda url: json.dumps(dict(value=rows, **extra)).encode()


class Routes(unittest.TestCase):
    def test_iris_repeated_links_and_unrelated_site(self):
        data = b"""<a href="https://www.ft.dk/samling/20231/lovforslag/L159/bilag/1">a</a>
          <a href="https://www.ft.dk/ripdf/samling/20231/lovforslag/l159/d.pdf">b</a>
          <a href="https://example.org/samling/20231/lovforslag/l1/">c</a>
          <a href="https://www.ft.dk/samling/20241/lovforslag/L159/">d</a>"""
        self.assertEqual(dk.iris_refs(data), [("20231", 159), ("20241", 159)])

    def test_no_guess_from_unlinked_prose(self):
        with self.assertRaises(Review):
            dk.by_article(lambda _: b"<h1>20231 L 70 became law</h1>", 1)

    def test_reused_bill_number_without_session(self):
        with self.assertRaises(Review):
            dk.lookup(payload(example()), bill="L70")

    def test_same_number_wrong_session(self):
        with self.assertRaises(Review):
            dk.lookup(payload(example()), session="20261", bill="L 70")

    def test_compact_and_spaced_forms(self):
        answers = [
            dk.lookup(payload(example()), session="20231", bill=n) for n in ("L70", "L 70", "l70")
        ]
        self.assertEqual(answers[0], answers[1])
        self.assertEqual(answers[1], answers[2])
        with self.assertRaises(Review):
            dk.number("L70A")

    def test_pagination_is_not_exhaustion(self):
        with self.assertRaises(Review):
            dk.lookup(payload(example(), **{"odata.nextLink": "next"}), title="synthetic")

    def test_same_title_is_only_a_candidate(self):
        seed = example()
        peer = example(id=100, nummer="L 159", titel="Synthetic title  ")
        unrelated = example(id=101, nummer="L 160", titel="Synthetic title amended")
        self.assertEqual(dk.same_title(payload(seed, peer, unrelated), seed), [peer])
        self.assertFalse(dk.refiling_clues(seed, xml(b"<r>Same title</r>"))["found"])

    def test_both_lexical_clues_are_local_to_the_notes(self):
        cite = "Folketingstidende 2023-2024, tillæg A L 70 som fremsat"
        for text, result in [
            (cite + " genfremsættes hermed", True),
            (cite + "x" * 2500 + " genfremsættes hermed", False),
            (cite.replace("L 70", "L 701") + " genfremsættes hermed", False),
        ]:
            root = xml(f"<r>{text}</r>".encode())
            self.assertEqual(dk.refiling_clues(example(), root)["nearby_refiling_phrase"], result)

    def test_positive_vote_not_assent(self):
        for status in ("Bortfaldet", "3.beh./Vedtaget"):
            row = example(Sagsstatus={"status": status})
            self.assertIsNone(dk.summary(row)["law"])
            with self.assertRaises(Review):
                dk.document(lambda _: self.fail("must not request act"), row, "law")

    def test_missing_or_contradictory_law(self):
        for row in (example(Sagsstatus={"status": "Stadfæstet"}), example(lovnummer="615")):
            with self.assertRaises(Review):
                dk.summary(row)

    def test_law_year_comes_from_act(self):
        row = example(
            Sagsstatus={"status": "Stadfæstet"},
            lovnummer="615",
            lovnummerdato="2024-06-11T00:00:00",
        )
        self.assertTrue(dk.summary(row)["law"]["xml"].endswith("/2024/615/xml"))

    def test_valid_bill_xml_is_still_not_an_act(self):
        row = example(
            Sagsstatus={"status": "Stadfæstet"},
            lovnummer="615",
            lovnummerdato="2024-06-11T00:00:00",
        )
        raw = b"<D><Meta><DocumentType>LSV L</DocumentType><Status>Valid</Status></Meta></D>"
        with self.assertRaises(Review):
            dk.document(lambda _: raw, row, "law")

    def test_ambiguous_sections_never_default_to_first(self):
        p = b'<Paragraf localId="4"><Stk>alpha <i>beta</i></Stk></Paragraf>'
        self.assertEqual(dk.section(xml(b"<r>" + p + b"</r>"), 4), ["alpha beta"])
        with self.assertRaises(Review):
            dk.section(xml(b"<r>" + p + p + b"</r>"), 4)

    def test_vod_rows_move_and_linear_is_excluded(self):
        rows = {
            2: {"A": "Denmark"},
            8: {"A": "VOD services"},
            9: {"A": "Domestic financial obligations"},
            23: {"A": "Denmark"},
            29: {"A": "Targeting financial obligations"},
            47: {"A": "Denmark"},
            54: {"A": "Country"},
            60: {"A": "Denmark"},
        }
        with patch("avlaw_routes.checks.sheet", return_value=rows):
            hits = checks.vod_rows(None, "Denmark")
            self.assertEqual([hits[k][0] for k in ("domestic", "targeting")], [23, 47])
            rows[24] = {"A": "Denmark"}
            with self.assertRaises(Review):
                checks.vod_rows(None, "Denmark")

    def test_amendment_preserves_exceptions_and_stops_at_next_section(self):
        raw = b"""<AendringNyTekst>
            <Paragraf localId="73a"><Stk>Rule</Stk></Paragraf>
            <Stk><Explicatus>Stk. 2.</Explicatus> Exception</Stk>
            <Stk><Explicatus>Stk. 3.</Explicatus> Term</Stk>
            <Stk><Explicatus>Stk. 4.</Explicatus> Cross-reference</Stk>
            <Paragraf localId="74"><Stk>Other rule</Stk></Paragraf>
            </AendringNyTekst>"""
        self.assertEqual(
            dk.section(xml(raw), "73a"),
            ["Rule", "Stk. 2. Exception", "Stk. 3. Term", "Stk. 4. Cross-reference"],
        )
        with self.assertRaises(Review):
            dk.section(xml(raw.replace(b"Stk. 2.", b"Stk. 5.")), "73a")

    def test_never_attach_stray_siblings(self):
        data = b'<r><Paragraf localId="1"><Stk>A</Stk></Paragraf><Stk>B</Stk></r>'
        with self.assertRaises(Review):
            dk.section(xml(data), "1")

    def test_equal_boundary_change_invalidates_old_reading(self):
        with patch.dict(checks.REVIEWED, {"threshold": digest("more than 5%")}):
            checks.guard("threshold", "more than 5%")
            with self.assertRaises(Review):
                checks.guard("threshold", "at least 5%")

    def test_duplicate_heading_requires_review(self):
        with self.assertRaises(Review):
            checks.passage("heading old end heading new end", "heading", "end")

    def test_commencement_boundary_is_not_a_finding_of_breach(self):
        start = date(2027, 1, 1)
        self.assertEqual(checks.timing(date(2026, 12, 31), start), "WATCH")
        self.assertEqual(checks.timing(start, start), "RECHECK_CURRENT_TEXT")


if __name__ == "__main__":
    unittest.main()
