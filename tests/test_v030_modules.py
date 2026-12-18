"""Offline tests for the v0.3.0 modules: sources, lineage, transition, link healer,
gazette radar, live probe, country parsers. Synthetic fixtures only; no network."""

import json
import tempfile
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError

from nb_law_routes import checks, gazette_radar, lineage, link_healer, live, transition
from nb_law_routes.countries import base, lv, se
from nb_law_routes.sources import HOSTS, Review, Sources, classify_error, safe_redirect


class FakeResp:
    def __init__(self, url, status=200, body=b"ok", headers=None):
        self._url, self.status, self._body = url, status, body
        self.headers = headers or {}

    def geturl(self):
        return self._url

    def getcode(self):
        return self.status

    def read(self, n=-1):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeOpener:
    def __init__(self, table):
        self.table, self.calls = table, []

    def open(self, req, timeout=None):
        self.calls.append((req.full_url, dict(req.header_items())))
        status, body = self.table.get(req.full_url, (200, b"body"))
        if status >= 400:
            raise HTTPError(req.full_url, status, "err", {}, BytesIO(body))
        return FakeResp(req.full_url, status, body)


def quiet_sources(table=None, **kw):
    clock = [0.0]
    slept = []

    def sleep(s):
        slept.append(s)
        clock[0] += s

    src = Sources(opener=FakeOpener(table or {}), clock=lambda: clock[0], sleep=sleep, **kw)
    return src, slept


class SourcesTests(unittest.TestCase):
    def test_no_secondary_database_hosts(self):
        for h in HOSTS:
            self.assertNotIn("obs.coe.int", h)

    def test_unlisted_host_refused(self):
        src, _ = quiet_sources()
        with self.assertRaises(Review):
            src("https://example.org/x")
        with self.assertRaises(Review):
            src("http://oda.ft.dk/api/Sag(1)")

    def test_credentials_and_ports_refused(self):
        src, _ = quiet_sources()
        with self.assertRaises(Review):
            src("https://user:pw@oda.ft.dk/api/Sag(1)")
        with self.assertRaises(Review):
            src("https://oda.ft.dk:8443/api/Sag(1)")

    def test_politeness_interval_per_host(self):
        src, slept = quiet_sources()
        src("https://oda.ft.dk/a")
        src("https://oda.ft.dk/b")
        src("https://lovdata.no/c")
        self.assertEqual(len(slept), 1)
        self.assertGreaterEqual(slept[0], 1.1)

    def test_202_is_never_a_document(self):
        url = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32018L1808"
        src, _ = quiet_sources({url: (202, b"challenge")})
        with self.assertRaises(Review):
            src(url)
        self.assertEqual(src.response(url, accept_status=None).status, 202)

    def test_http_error_accept_status(self):
        url = "https://lovdata.no/missing"
        src, _ = quiet_sources({url: (404, b"nf")})
        with self.assertRaises(HTTPError):
            src.response(url)
        self.assertEqual(src.response(url, accept_status=None).status, 404)

    def test_manifest_records_hash(self):
        src, _ = quiet_sources({"https://lovdata.no/x": (200, b"abc")})
        src("https://lovdata.no/x")
        row = next(iter(src.manifest.values()))
        self.assertEqual(row["sha256"],
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_cellar_http_redirect_upgraded_and_off_host_refused(self):
        self.assertEqual(
            safe_redirect("https://publications.europa.eu/resource/celex/32018L1808",
                          "http://publications.europa.eu/resource/cellar/abc"),
            "https://publications.europa.eu/resource/cellar/abc")
        with self.assertRaises(Review):
            safe_redirect("https://lovdata.no/a", "http://lovdata.no/b")
        with self.assertRaises(Review):
            safe_redirect("https://lovdata.no/a", "https://evil.example/b")

    def test_robots_disallow_is_respected(self):
        table = {"https://lovdata.no/robots.txt": (200, b"User-agent: *\nDisallow: /private\n")}
        src, _ = quiet_sources(table, robots=True)
        with self.assertRaises(Review):
            src("https://lovdata.no/private/x")
        self.assertEqual(src("https://lovdata.no/public"), b"body")

    def test_classify_proxy_block(self):
        from urllib.error import URLError
        info = classify_error(URLError("Tunnel connection failed: 403 Forbidden"))
        self.assertEqual(info["state"], "BLOCKED")


class LineageTests(unittest.TestCase):
    def test_celex_validation(self):
        self.assertEqual(lineage.split_celex("32019L0789"), ("2019", "L", "789"))
        with self.assertRaises(Review):
            lineage.split_celex("2019/789")

    def test_identity_strings_bilingual(self):
        ident = lineage.identity_strings("32024R1083")
        self.assertEqual(ident["en"], "Regulation (EU) 2024/1083")
        self.assertEqual(ident["fr"], "Règlement (UE) 2024/1083")

    def test_all_five_acts_seeded(self):
        for celex in ("32018L1808", "32019L0789", "32019L0790", "32019L0882", "32024R1083"):
            self.assertIn(celex, lineage.ACTS)

    def test_lineage_never_claims_transposition(self):
        out = lineage.lineage("32019L0789", as_of="2026-12-18")
        blob = json.dumps(out, ensure_ascii=False).lower()
        self.assertNotIn("fully transposed", blob)
        self.assertNotIn("correctly transposed", blob)
        self.assertEqual(out["countries"]["NO"]["status"], "traced")

    def test_untraced_country_says_nothing(self):
        out = lineage.lineage("32024R1083", countries=["EE"])
        row = out["countries"]["EE"]
        self.assertEqual(row["status"], "not_traced_here")

    def test_cellar_text_check_requires_identity_and_date(self):
        act = lineage.ACTS["32018L1808"]
        good = f"<html><body>Directive (EU) 2018/1808 ... {act['deadline']['en']}</body></html>"
        self.assertEqual(lineage.check_cellar_text("32018L1808", good.encode(), "en")["action"],
                         "VERIFIED")
        bad = b"<html><body>Directive (EU) 2018/1809</body></html>"
        self.assertEqual(lineage.check_cellar_text("32018L1808", bad, "en")["action"], "REVIEW")

    def test_fetch_cellar_sends_language_negotiation(self):
        seen = {}

        def fetch(url, headers=None):
            seen.update(url=url, headers=headers)
            return b"<p>Directive (EU) 2019/789</p>"

        lineage.fetch_cellar(fetch, "32019L0789", "fr")
        self.assertTrue(seen["url"].endswith("/celex/32019L0789"))
        self.assertTrue(seen["headers"]["Accept-Language"].startswith("fr"))


class TransitionTests(unittest.TestCase):
    def test_missing_trigger_abstains(self):
        out = transition.decide_transition("fi-511-2025-permit-fee", {}, as_of="2026-12-18")
        self.assertEqual(out["action"], "ABSTAIN")

    def test_pending_matter_keeps_old_tariff(self):
        out = transition.decide_transition(
            "fi-511-2025-permit-fee",
            {"application_date": "2025-11-03", "decision_date": "2026-02-01"},
            as_of="2026-12-18")
        self.assertEqual(out["action"], "APPLY_OLD_REGIME")

    def test_new_application_new_regime(self):
        out = transition.decide_transition(
            "fi-511-2025-permit-fee",
            {"application_date": "2026-03-01", "decision_date": "2026-04-01"},
            as_of="2026-12-18")
        self.assertEqual(out["action"], "APPLY_NEW_REGIME")

    def test_reporting_due_only_from_first_reporting_date(self):
        f = transition.decide_transition
        self.assertEqual(f("no-lov-2025-02-28-2", {}, as_of="2028-08-31",
                           question="reporting")["action"], "NOT_YET_DUE")
        self.assertEqual(f("no-lov-2025-02-28-2", {}, as_of="2028-09-01",
                           question="reporting")["action"], "REPORT_DUE")

    def test_unseeded_commencement_abstains(self):
        out = transition.decide_transition("no-lovvedtak-2-2026-2027",
                                           {"event_date": "2027-02-01"}, as_of="2027-02-01")
        self.assertIn(out["action"], ("ABSTAIN", "REVIEW"))

    def test_event_before_commencement(self):
        out = transition.decide_transition("dk-615-2024", {"event_date": "2024-06-30"},
                                           as_of="2026-12-18")
        self.assertEqual(out["action"], "APPLY_OLD_REGIME")
        out = transition.decide_transition("dk-615-2024", {"event_date": "2024-07-01"},
                                           as_of="2026-12-18")
        self.assertEqual(out["action"], "APPLY_NEW_REGIME")

    def test_future_commencement_not_applied_before_as_of(self):
        out = transition.decide_transition("fi-1230-2026", {"event_date": "2027-03-01"},
                                           as_of="2026-12-18")
        self.assertIn(out["action"], ("REVIEW", "ABSTAIN"))

    def test_bad_date_refused(self):
        with self.assertRaises(ValueError):
            transition.decide_transition("dk-615-2024", {"event_date": "1.7.2024"},
                                         as_of="2026-12-18")


HUDOC_SHELL = (b"<html><head><title>HUDOC</title><script>" + b"x" * 16000 +
               b"</script></head><body><div id='app'></div></body></html>")


class LinkHealerTests(unittest.TestCase):
    def test_hudoc_proposes_conversion_endpoint(self):
        out = link_healer.propose('https://hudoc.echr.coe.int/eng#{"itemid":["001-155105"]}')
        self.assertEqual(out["action"], "PROPOSED_UNVERIFIED")
        self.assertIn("conversion/docx/html/body", out["proposed"])
        self.assertIn("001-155105", out["proposed"])

    def test_eurlex_to_cellar(self):
        out = link_healer.propose(
            "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32019L0790")
        self.assertEqual(out["proposed"], lineage.CELLAR + "32019L0790")

    def test_eurlex_eli_to_cellar(self):
        out = link_healer.propose("https://eur-lex.europa.eu/eli/reg/2024/1083/oj")
        self.assertEqual(out["proposed"], lineage.CELLAR + "32024R1083")

    def test_hudoc_shell_detected_and_conversion_verified(self):
        url = 'https://hudoc.echr.coe.int/eng#{"itemid":["001-155105"]}'
        body = b"<html><body><p>JUDGMENT</p><p>THE FACTS</p><p>FOR THESE REASONS, THE COURT</p></body></html>"

        def get(u):
            return (200, body) if "conversion" in u else (200, HUDOC_SHELL)

        out = link_healer.heal(url, get)
        self.assertEqual(out["action"], "VERIFIED")
        self.assertEqual(out["checks"][0]["finding"], "false_200_application_shell")

    def test_conversion_without_judgment_text_is_review(self):
        url = 'https://hudoc.echr.coe.int/eng#{"itemid":["001-155105"]}'
        out = link_healer.heal(url, lambda u: (200, HUDOC_SHELL))
        self.assertEqual(out["action"], "REVIEW")

    def test_waf_202_then_cellar_identity(self):
        url = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32019L0882"

        def get(u):
            if "eur-lex" in u:
                return 202, b""
            return 200, b"<p>Directive (EU) 2019/882 of the European Parliament</p>"

        out = link_healer.heal(url, get)
        self.assertEqual(out["checks"][0]["finding"], "http_202_bot_challenge_not_a_document")
        self.assertEqual(out["action"], "VERIFIED")

    def test_cellar_wrong_act_is_review(self):
        url = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32019L0882"
        out = link_healer.heal(url, lambda u: (200, b"<p>Directive (EU) 2019/790</p>"))
        self.assertEqual(out["action"], "REVIEW")

    def test_wayback_stub_rejected(self):
        url = "https://web.archive.org/web/2020/https://example.org/a.pdf"
        out = link_healer.heal(url, lambda u: (200, b"<html>Hrm.</html>"))
        self.assertEqual(out["action"], "REJECTED")
        self.assertTrue(out["problems"])

    def test_wayback_real_pdf_accepted(self):
        url = "https://web.archive.org/web/2020/https://example.org/a.pdf"
        out = link_healer.heal(url, lambda u: (200, b"%PDF-1.7\n" + b"0" * 400))
        self.assertEqual(out["action"], "VERIFIED")

    def test_legacy_sfs_link(self):
        out = link_healer.propose("https://lagen.nu/1991:1469")
        self.assertEqual(out["proposed"], "https://data.riksdagen.se/dokument/sfs-1991-1469.html")

    def test_resolve_citation_forms(self):
        res = link_healer.resolve_citation(
            "Directive (EU) 2018/1808, Règlement (UE) 2024/1083, SFS 2026:1903, "
            "LOV-2025-02-28-2")
        kinds = {(c["kind"], c["id"]) for c in res["candidates"]}
        self.assertIn(("eu_celex", "32018L1808"), kinds)
        self.assertIn(("eu_celex", "32024R1083"), kinds)
        self.assertIn(("se_sfs", "2026:1903"), kinds)
        self.assertIn(("no_lovdata", "LOV-2025-02-28-2"), kinds)

    def test_eu_number_is_not_misread_as_finlex(self):
        res = link_healer.resolve_citation("lag 1230/2026 and Directive (EU) 2018/1808")
        ids = [c["id"] for c in res["candidates"] if c["kind"] == "fi_finlex"]
        self.assertEqual(ids, ["1230/2026"])

    def test_unrecognised_citation(self):
        self.assertEqual(link_healer.resolve_citation("random words")["action"], "NOT_RECOGNISED")


def stortinget_case(step5_events):
    return {
        "id": 200243,
        "henvisning": "Prop. 41 LS (2025-2026), Innst. 31 L (2026-2027), Lovvedtak 2 (2026-2027)",
        "korttittel": "Endringer i åndsverkloven",
        "saksgang": {"saksgang_steg_liste": [
            {"steg_nummer": 1, "id": "FREMMET", "navn": "Fremmet",
             "saksgang_hendelse_liste": [{"id": "a", "dato": "2026-03-01T00:00:00"}]},
            {"steg_nummer": 2, "id": "INNSTILLING", "navn": "Innstilling",
             "saksgang_hendelse_liste": []},
            {"steg_nummer": 3, "id": "BEH1", "navn": "Behandling",
             "saksgang_hendelse_liste": [{"id": "b", "dato": "2026-11-24T00:00:00"}]},
            {"steg_nummer": 4, "id": "BEH2LOV", "navn": "Andre gangs behandling",
             "saksgang_hendelse_liste": [{"id": "c", "dato": "2026-12-01T00:00:00"}]},
            {"steg_nummer": 5, "id": "LOV", "navn": "Lov",
             "saksgang_hendelse_liste": step5_events},
        ]},
    }


class CountryParserTests(unittest.TestCase):
    def test_stortinget_no_assent_is_adopted_only(self):
        out = checks.norway_lovvedtak_status(json.dumps(stortinget_case([])), date(2026, 12, 18))
        self.assertEqual(out["stage"], "adopted")
        self.assertFalse(out["case"]["assent_recorded"])
        self.assertEqual(out["case"]["second_reading_date"], "2026-12-01")

    def test_stortinget_assent_needs_review(self):
        raw = json.dumps(stortinget_case([{"id": "d", "dato": "/Date(1797379200000+0100)/"}]))
        out = checks.norway_lovvedtak_status(raw, date(2027, 1, 1))
        self.assertEqual(out["stage"], "assented")
        self.assertEqual(out["action"], "REVIEW")

    def test_stortinget_wrong_reference_refused(self):
        case = stortinget_case([])
        case["henvisning"] = "Lovvedtak 3 (2026-2027)"
        with self.assertRaises(Review):
            checks.parse_stortinget_case(json.dumps(case))

    def test_likumi_parser_articles_and_status(self):
        html = """<html><head><title>Elektronisko plašsaziņas līdzekļu likums | Latvijas Vēstnesis
        </title></head><body><div>Statuss: Spēkā esošs</div><div>Pieņemts: 12.07.2010.</div>
        <p>1.pants. Termini</p><p>Likumā lietoti termini.</p><p>2.pants. Mērķis</p>
        <p>Likuma mērķis.</p><p>Pārejas noteikumi</p><p>1. Pirmais noteikums.</p></body></html>"""
        out = lv.parse_likumi_html(html)
        self.assertEqual(out["title"], "Elektronisko plašsaziņas līdzekļu likums")
        self.assertEqual([a["number"] for a in out["articles"]], ["1", "2"])
        self.assertEqual(out["action"], "PARSED")

    def test_likumi_duplicates_force_review(self):
        html = "<title>X likums</title><p>1. pants. A</p><p>1. pants. B</p>"
        self.assertEqual(lv.parse_likumi_html(html)["action"], "REVIEW")

    def test_saeima_urgency_revoked_requires_three_readings(self):
        events = [
            {"date": "2026-09-01", "event": "submitted"},
            {"date": "2026-09-10", "event": "urgency_granted", "document": "#1454/Lp14"},
            {"date": "2026-10-01", "event": "urgency_revoked", "document": "1133/Lm14"},
            {"date": "2026-10-15", "event": "first_reading"},
            {"date": "2026-11-15", "event": "second_reading"},
        ]
        out = lv.saeima_stage(events, as_of="2026-12-18")
        self.assertEqual(out["readings_needed"], 3)
        self.assertEqual(out["stage"], "tabled")
        self.assertTrue(out["warnings"])

    def test_snapshot_sha_mismatch_refused(self):
        raw = "1 straipsnis. Tekstas. 2 straipsnis. Kitas."
        with self.assertRaises(Review):
            base.parse_statute_snapshot(raw, country="LT", expected_sha256="0" * 64)

    def test_snapshot_pinned_hash_verifies(self):
        raw = "§ 1. Esimene. § 2. Teine."
        import hashlib
        pin = hashlib.sha256(raw.encode()).hexdigest()
        out = base.parse_statute_snapshot(raw, country="EE", expected_sha256=pin)
        self.assertEqual(out["action"], "VERIFIED_SNAPSHOT")
        self.assertEqual(out["unit_count"], 2)

    def test_snapshot_unpinned_is_review(self):
        out = base.parse_statute_snapshot("1 straipsnis. A.", country="LT")
        self.assertEqual(out["action"], "REVIEW")

    def test_riksdagen_dokumentlista_and_sfs_html(self):
        listing = json.dumps({"dokumentlista": {"dokument": [{
            "dok_id": "sfs-1991-1469", "beteckning": "1991:1469",
            "titel": "Yttrandefrihetsgrundlag (1991:1469)",
            "undertitel": "t.o.m. SFS 2026:1903", "publicerad": "2026-12-17"}]}})
        hit = se.parse_dokumentlista(listing, "2026:1903")
        self.assertEqual(hit["beteckning"], "1991:1469")
        html = ('<p>Ändrad: t.o.m. SFS 2026:1903</p><a name="K3"></a>'
                '<a name="K3P2"></a><p>2 § textning, tolkning, uppläst text</p>')
        parsed = se.parse_sfs_html(html)
        self.assertEqual(parsed["amended_up_to"], "2026:1903")
        self.assertIn("textning", parsed["units"]["3:2"])

    def test_se_gazette_pdf_url(self):
        self.assertEqual(
            se.resolve("SFS 2026:1903")["urls"]["gazette_pdf"],
            "https://www.svenskforfattningssamling.se/sites/default/files/sfs/2026-11/"
            "SFS2026-1903.pdf")


class RadarTests(unittest.TestCase):
    def watch(self, body_text):
        return [{"id": "t", "url": "https://data.stortinget.no/eksport/sak?sakid=1",
                 "what": "test", "extract": lambda b: ("adopted", body_text, {})}]

    def test_baseline_then_no_change_then_change(self):
        quote = "Lovvedtak 2 (2026-2027) adopted text"
        body = ("{" + json.dumps({"t": quote})[1:]).encode()
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / gazette_radar.STATE_FILE
            r1 = gazette_radar.run(lambda u: body, state_path=state, watches=self.watch(quote))
            self.assertEqual(r1["events"][0]["action"], "BASELINE")
            r2 = gazette_radar.run(lambda u: body, state_path=state, watches=self.watch(quote))
            self.assertEqual(r2["events"][0]["action"], "NO_CHANGE")
            w = self.watch(quote)
            w[0]["extract"] = lambda b: ("assented", quote, {})
            r3 = gazette_radar.run(lambda u: body, state_path=state, watches=w)
            self.assertEqual(r3["events"][0]["action"], "STAGE_CHANGED")
            self.assertEqual(r3["events"][0]["previous_stage"], "adopted")

    def test_quote_must_be_verbatim_and_long_enough(self):
        body = b'{"t": "something else entirely here"}'
        r = gazette_radar.run(lambda u: body, state_path=None,
                              watches=self.watch("Lovvedtak 2 (2026-2027) adopted"))
        self.assertEqual(r["events"][0]["action"], "REVIEW")
        r = gazette_radar.run(lambda u: body, state_path=None, watches=self.watch("short"))
        self.assertEqual(r["events"][0]["action"], "REVIEW")

    def test_budget_skips(self):
        ticks = iter([0, 301, 301, 301, 301])
        r = gazette_radar.run(lambda u: b"", state_path=None, watches=self.watch("x" * 30),
                              clock=lambda: next(ticks), write_state=False)
        self.assertEqual(r["events"][0]["action"], "SKIPPED_BUDGET")

    def test_host_allowlist(self):
        w = self.watch("x" * 30)
        w[0]["url"] = "https://example.org/feed"
        with self.assertRaises(Review):
            gazette_radar.run(lambda u: b"", state_path=None, watches=w)

    def test_fetch_failure_is_unverified(self):
        def boom(u):
            raise OSError("Tunnel connection failed: 403 Forbidden")

        r = gazette_radar.run(boom, state_path=None, watches=self.watch("x" * 30))
        self.assertEqual(r["events"][0]["action"], "UNVERIFIED")

    def test_default_watches_are_official_and_debranded(self):
        for w in gazette_radar.WATCHES:
            self.assertNotIn("iris", w["id"].lower())
            self.assertNotIn("merlin", w["what"].lower())


class LiveProbeTests(unittest.TestCase):
    def test_probe_reports_status_honestly(self):
        table = {
            "https://lovdata.no/a": (200, b"doc"),
            "https://eur-lex.europa.eu/b": (202, b""),
            "https://data.riksdagen.se/c": (404, b"nf"),
        }
        src, _ = quiet_sources(table)
        eps = [("a", "https://lovdata.no/a", None), ("b", "https://eur-lex.europa.eu/b", None),
               ("c", "https://data.riksdagen.se/c", None), ("d", "https://example.org/d", None)]
        out = live.probe(src, eps)
        results = [r["result"] for r in out["endpoints"]]
        self.assertEqual(results, ["REACHED", "CHALLENGE_202", "HTTP_404", "REVIEW"])

    def test_endpoint_list_has_no_secondary_databases(self):
        for key, url, _ in live.ENDPOINTS:
            self.assertNotIn("obs.coe.int", url)


if __name__ == "__main__":
    unittest.main()
