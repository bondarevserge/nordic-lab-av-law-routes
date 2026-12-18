"""Small synthetic documents exercise identity, dates, text changes and multiple wordings."""

import json
import unittest
from hashlib import sha256
from urllib.request import Request

from nb_law_routes import finlex
from nb_law_routes.finlex.model import xml
from nb_law_routes.sources import HostRedirects, Review, Sources, digest

URI = "/akn/fi/act/statute-consolidated/2020/9/fin@20210234"
BASE = "https://opendata.finlex.fi/finlex/avoindata/v1/akn/fi/act/statute-consolidated/2020/9/"
TEXT = "Synthetic clause for replay, deliberately longer than thirty characters."
SECTIONS = f"""<hcontainer name="statuteProvisionsWrapper">
<section eId="sec_1"><num>1 §</num><subsection><p>{TEXT}</p></subsection></section>
</hcontainer>"""


def fixture(body=SECTIONS, version="20210234", label="20210234"):
    uri = URI.replace("20210234", version)
    return f"""<akomaNtoso><act>
    <meta><identification>
      <FRBRWork><FRBRuri value="{uri.rsplit("/", 1)[0]}"/></FRBRWork>
      <FRBRExpression><FRBRuri value="{uri}"/>
        <FRBRlanguage language="fin"/>
        <FRBRversionNumber value="{label}"/>
        <FRBRdate name="dateConsolidated" date="2026-03-01"/>
        <FRBRalias name="eli" value="https://example.org/ajantasa/2021-10-12/fin"/>
      </FRBRExpression>
    </identification><proprietary><typeStatute refersTo="#act"/></proprietary></meta>
    <preface><docTitle>Synthetic rule</docTitle></preface>
    <body>{body}</body></act></akomaNtoso>""".encode()


def read(raw):
    return finlex.read_section("9/2020", "1", version="20210234", fetch=lambda url: raw)


def check_record():
    return dict(
        format="akn",
        identity=URI,
        section_id="sec_1",
        subsection=1,
        point=None,
        source_sha256=sha256(fixture()).hexdigest(),
        clause_sha256=digest(TEXT),
    )


class SourceChecks(unittest.TestCase):
    def test_exact_identity(self):
        out = read(fixture())
        self.assertEqual(out["action"], "TEXT")
        self.assertEqual(out["wordings"][0]["text"], "1 § " + TEXT)
        self.assertTrue(out["url"].endswith("fin%4020210234"))
        self.assertEqual(out["metadata"]["consolidation_field"], "2026-03-01")

    def test_different_expression(self):
        with self.assertRaisesRegex(ValueError, "Wrong work"):
            read(fixture(version="20210001"))

    def test_metadata_conflict(self):
        self.assertEqual(read(fixture(label="20210001"))["action"], "REVIEW")

    def test_missing_operative_text(self):
        out = read(fixture('<hcontainer name="contentAbsent"/>'))
        self.assertEqual(out["document_status"], "metadata_only")
        self.assertEqual(out["action"], "REVIEW")

    def test_multiple_wordings_are_preserved(self):
        body = SECTIONS.replace(
            "</hcontainer>",
            '<section eId="sec_1v20200009"><num>1 §</num><subsection><p>Earlier synthetic text.</p></subsection></section></hcontainer>',
        )
        result = read(fixture(body))
        self.assertEqual(result["action"], "REVIEW")
        self.assertEqual([s["loc"] for s in result["wordings"]], ["§1", "§1~2"])

    def test_expressions_are_identifiers(self):
        for v in [None, "2021-12-31", "latest", "../", "2021"]:
            with self.subTest(v=v), self.assertRaises(ValueError):
                finlex.read_section(
                    "9/2020", "1", version=v, fetch=lambda _: self.fail("unexpected request")
                )

    def test_must_choose_one_form(self):
        with self.assertRaises(ValueError):
            finlex.read_section(
                "9/2020", "1", version="20210234", original=True, fetch=lambda _: self.fail()
            )

    def test_repeated_cursor(self):
        entries = [
            dict(akn_uri=BASE + "fin%40" + str(20210200 + n), modified="2026-01-01")
            for n in range(10)
        ]
        with self.assertRaisesRegex(ValueError, "Repeated"):
            finlex.list_versions("9/2020", fetch=lambda _: json.dumps(entries).encode())

    def test_deleted_expressions_are_skipped(self):
        entries = [
            dict(akn_uri=BASE + "fin%4020210234", modified="2026-01-01"),
            dict(akn_uri=BASE + "swe%4020210234", modified="2026-01-01", status="DELETED"),
        ]
        out = finlex.list_versions("9/2020", fetch=lambda _: json.dumps(entries).encode())
        self.assertEqual(len(out["versions"]), 1)
        self.assertEqual(out["versions"][0]["version"], "20210234")

    def test_unchanged_clause_in_different_download(self):
        item = check_record()
        self.assertEqual(finlex.check_clause(item, fixture()), ("match", TEXT))
        new = fixture().replace(b"Synthetic rule", b"New formatting")
        self.assertEqual(finlex.check_clause(item, new), ("same_clause_new_response", TEXT))

    def test_changed_clause_never_passes(self):
        changed = fixture().replace(b"Synthetic clause", b"Different clause")
        with self.assertRaisesRegex(ValueError, "Passage changed"):
            finlex.check_clause(check_record(), changed)

    def test_wrong_document_identity_never_passes(self):
        with self.assertRaisesRegex(ValueError, "Unexpected AKN"):
            finlex.check_clause(check_record(), fixture(version="20010001"))

    def test_failure_does_not_reuse_previous_answer(self):
        calls = []

        def empty(url):
            calls.append(url)
            return b""

        out = finlex.verify(fetch=empty)
        self.assertEqual(out["action"], "REVIEW")
        self.assertEqual(out["counts"], {"review": 34})
        self.assertEqual(len(calls), len(set(calls)))
        self.assertFalse(any("wording" in r for r in out["clauses"]))

    def test_xml_declarations(self):
        with self.assertRaises(ValueError):
            xml(b"<!DOCTYPE test><root />")

    def test_reject_external_redirect(self):
        with self.assertRaises(Review):
            HostRedirects().redirect_request(
                Request("https://www.finlex.fi/"), None, 302, "", {}, "https://example.org/"
            )

    def test_source_host_allowlist(self):
        for url in ["http://www.finlex.fi/", "https://example.org/"]:
            with self.assertRaises(Review):
                Sources()(url)
