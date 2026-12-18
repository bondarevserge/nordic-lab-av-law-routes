"""Offline unit tests for SE, LV, LT, EE modular country adapters and legal-stage typing."""

import unittest
from datetime import date

from nb_law_routes.countries import (
    ADAPTERS,
    LEGAL_STAGES,
    PAYMENT_STAGES,
    classify_payment_stage,
    classify_stage,
    ee,
    get_adapter,
    lt,
    lv,
    se,
)
from nb_law_routes.sources import Review


class StageContractTests(unittest.TestCase):
    def test_all_seven_legal_stages_and_five_payment_stages(self):
        self.assertEqual(
            LEGAL_STAGES,
            ("draft", "tabled", "adopted", "assented", "published", "in-force", "repealed"),
        )
        self.assertEqual(
            PAYMENT_STAGES,
            ("announced", "allocated", "contracted", "disbursed", "paid"),
        )
        for st in ("draft", "tabled", "adopted", "assented"):
            res = classify_stage(declared_stage=st, as_of=date(2026, 12, 17))
            self.assertFalse(res["is_in_force"])
            self.assertEqual(res["action"], "WATCH")

        pre = classify_stage(
            declared_stage="published", as_of=date(2026, 12, 31), commencement=date(2027, 1, 1)
        )
        self.assertFalse(pre["is_in_force"])
        self.assertEqual(pre["action"], "WATCH")

        at = classify_stage(
            declared_stage="published", as_of=date(2027, 1, 1), commencement=date(2027, 1, 1)
        )
        self.assertTrue(at["is_in_force"])
        self.assertEqual(at["action"], "RECHECK_CURRENT_TEXT")

        no_date = classify_stage(declared_stage="published", as_of=date(2026, 12, 17))
        self.assertFalse(no_date["is_in_force"])
        self.assertEqual(no_date["action"], "REVIEW")

        rep = classify_stage(
            declared_stage="in-force",
            as_of=date(2027, 1, 1),
            commencement=date(2020, 1, 1),
            repealed_on=date(2027, 1, 1),
        )
        self.assertFalse(rep["is_in_force"])
        self.assertEqual(rep["effective_stage"], "repealed")

        for pst in ("announced", "allocated", "contracted"):
            self.assertFalse(classify_payment_stage(pst)["counts_as_paid"])
        for pst in ("disbursed", "paid"):
            self.assertTrue(classify_payment_stage(pst)["counts_as_paid"])

    def test_invalid_stage_rejected(self):
        with self.assertRaises(Review):
            classify_stage(declared_stage="rumored", as_of=date(2026, 12, 17))
        with self.assertRaises(Review):
            classify_payment_stage("promised")

    def test_adapter_registry(self):
        self.assertEqual(set(ADAPTERS), {"se", "lv", "lt", "ee"})
        self.assertIs(get_adapter("SE"), se)
        with self.assertRaises(ValueError):
            get_adapter("xx")


class SwedenAdapterTests(unittest.TestCase):
    def test_url_builders_and_resolve(self):
        info = se.resolve("SFS 2026:1903")
        self.assertEqual(info["urls"]["gazette_pdf"], "https://www.svenskforfattningssamling.se/sites/default/files/sfs/2026-11/SFS2026-1903.pdf")
        self.assertEqual(
            info["urls"]["riksdagen_consolidated_base"],
            "https://data.riksdagen.se/dokument/sfs-1991-1469.html",
        )
        self.assertTrue(info["urls"]["regulator"].startswith("https://mediemyndigheten.se/"))
        with self.assertRaises(Review):
            se.split_sfs("bad-id")

    def test_sfs_2026_1903_vs_sfs_2010_696_must_carry(self):
        ygl = "SFS 2026:1903 3 kap. 2 § andra stycket 3. krav på grund av medlemskapet i Europeiska unionen."
        rtvl = "SFS 2010:696 9 kap. 1 § och 2 § vidarebefordra högst fyra tv-program i allmänhetens tjänst."
        res = se.check("must_carry", as_of=date(2026, 12, 17), ygl_text=ygl, rtvl_text=rtvl)
        self.assertEqual(res["action"], "WATCH")
        self.assertFalse(res["constitutional_instrument"]["stage"]["is_in_force"])
        self.assertTrue(res["statutory_instrument"]["stage"]["is_in_force"])

        # Missing EU condition flips to REVIEW
        bad = se.check_must_carry("SFS 2026:1903 3 kap. 2 § 3.", rtvl, as_of=date(2026, 12, 17))
        self.assertEqual(bad["action"], "REVIEW")

    def test_sfs_2026_2107_incentive_handover_and_payment_split(self):
        text = "SFS 2026:2107 ändring i förordningen (2022:1386). Träder i kraft 2027-01-01."
        res = se.check(
            "incentive_handover", as_of=date(2026, 12, 17), text=text, payment_stage="announced"
        )
        self.assertEqual(res["action"], "WATCH")
        self.assertFalse(res["stage"]["is_in_force"])
        self.assertFalse(res["payment"]["counts_as_paid"])

    def test_compare_and_fingerprints(self):
        p1 = {"ygl": "3 kap. 2 § text A"}
        p2 = {"ygl": "3 kap. 2 § text B"}
        self.assertEqual(se.compare(p1, p1)["action"], "MATCH")
        self.assertEqual(se.compare(p1, p2)["action"], "REVIEW")
        fps = se.fingerprints(p1)
        self.assertEqual(se.fingerprints(p1, fps)["action"], "MATCH")
        with self.assertRaises(Review):
            se.fingerprints(p2, fps)


class LatviaAdapterTests(unittest.TestCase):
    def test_url_builders_and_schema(self):
        urls = lv.resolve(likumi_id="214039", vestnesis_op="2026/101.2", neplp_path="lemumi")
        self.assertEqual(urls["urls"]["likumi"], "https://likumi.lv/ta/id/214039")
        self.assertEqual(urls["urls"]["vestnesis"], "https://www.vestnesis.lv/op/2026/101.2")
        self.assertEqual(urls["urls"]["neplp"], "https://www.neplp.lv/lv/lemumi")
        with self.assertRaises(Review):
            lv.likumi_url("not-a-number")
        with self.assertRaises(Review):
            lv.read(
                {
                    "id": "LV355",
                    "title": "Bad host",
                    "authority": "NEPLP",
                    "legal_stage": "in-force",
                    "source_url": "https://example.org/lv",
                }
            )

    def test_annex_diff_gate_detects_edits_and_fails_closed(self):
        before = [
            {"id": "A1", "service": "Channel 1", "share_pct": 51},
            {"id": "A2", "service": "Channel 2", "share_pct": 30},
        ]
        after = [
            {"id": "A1", "service": "Channel 1", "share_pct": 60},
            {"id": "A3", "service": "Channel 3", "share_pct": 40},
        ]
        diff = lv.compare(before, after)
        self.assertEqual(diff["action"], "REVIEW")
        self.assertEqual(diff["added"], ["A3"])
        self.assertEqual(diff["removed"], ["A2"])
        self.assertIn("A1", diff["modified"])
        self.assertEqual(lv.compare(before, before)["action"], "MATCH")

        record = {
            "id": "LV358",
            "title": "NEPLP annex update",
            "authority": "NEPLP",
            "legal_stage": "in-force",
            "commencement_date": "2026-01-01",
            "source_url": "https://www.neplp.lv/lv/lemumi/lv358",
            "annex": after,
        }
        checked = lv.check(record, as_of=date(2026, 12, 17), prior_annex=before)
        self.assertEqual(checked["action"], "REVIEW")
        self.assertEqual(checked["annex_diff"]["added"], ["A3"])

        with self.assertRaises(Review):
            lv.compare([], after)
        with self.assertRaises(Review):
            lv.compare([{"id": "A1"}, {"id": "A1"}], after)


class LithuaniaAdapterTests(unittest.TestCase):
    def test_url_builders_and_lrtk_check(self):
        urls = lt.resolve(tar_id="TAR.123456", eseimas_id="TAP.99", rtk_path="sprendimai", lkc_path="finansavimas")
        self.assertEqual(urls["urls"]["etar"], "https://www.e-tar.lt/portal/lt/legalAct/TAR.123456")
        self.assertEqual(urls["urls"]["rtk"], "https://www.rtk.lt/sprendimai")
        self.assertEqual(urls["urls"]["lkc"], "https://www.lkc.lt/finansavimas")

        lrtk = lt.check(
            {
                "id": "LT-G01",
                "title": "LRTK licensing decision",
                "authority": "LRTK",
                "legal_stage": "published",
                "commencement_date": "2027-01-01",
                "source_url": "https://www.rtk.lt/sprendimai/lt-g01",
            },
            as_of=date(2026, 12, 17),
        )
        self.assertEqual(lrtk["action"], "WATCH")
        self.assertFalse(lrtk["stage"]["is_in_force"])

    def test_allocation_replacement_vs_addition_diff(self):
        before = [
            {
                "project_id": "LKC-DFN-01",
                "title": "Dolce Far Niente",
                "order_id": "V-100",
                "amount_eur": 150000,
                "payment_stage": "allocated",
            }
        ]
        after = [
            {
                "project_id": "LKC-DFN-01",
                "title": "Dolce Far Niente",
                "order_id": "V-145",
                "replaces_order_id": "V-100",
                "amount_eur": 180000,
                "payment_stage": "allocated",
            },
            {
                "project_id": "LKC-NEW-02",
                "title": "Second Feature",
                "order_id": "V-146",
                "amount_eur": 90000,
                "payment_stage": "allocated",
            },
        ]
        diff = lt.compare(before, after)
        self.assertEqual(diff["action"], "REVIEW")
        self.assertEqual(len(diff["replacements"]), 1)
        self.assertEqual(diff["replacements"][0]["net_delta_eur"], 30000)
        self.assertTrue(diff["replacements"][0]["do_not_sum_with_prior"])
        self.assertEqual(len(diff["additions"]), 1)
        self.assertEqual(diff["total_before_eur"], 150000)
        self.assertEqual(diff["total_after_eur"], 270000)
        self.assertEqual(diff["net_delta_eur"], 120000)
        self.assertEqual(diff["naive_sum_overcount_eur"], 150000)
        self.assertTrue(diff["contains_pre_payment_allocations"])

    def test_ambiguous_same_order_amount_change_fails_closed(self):
        with self.assertRaises(Review):
            lt.compare(
                [{"project_id": "P1", "title": "Film", "order_id": "V-1", "amount_eur": 100}],
                [{"project_id": "P1", "title": "Film", "order_id": "V-1", "amount_eur": 150}],
            )


class EstoniaAdapterTests(unittest.TestCase):
    def test_url_builders(self):
        urls = ee.resolve(rt_id="12345678", ttja_path="meediateenused")
        self.assertEqual(urls["urls"]["riigiteataja"], "https://www.riigiteataja.ee/akt/12345678")
        self.assertEqual(urls["urls"]["ttja"], "https://ttja.ee/meediateenused")

    def test_quota_decision_shortfall_met_exempt_and_abstention(self):
        base = {
            "id": "EE-03",
            "title": "TTJA accessibility quota decision",
            "authority": "TTJA",
            "rt_i_ref": "RT I, 2025, 14",
            "legal_stage": "in-force",
            "commencement_date": "2025-07-01",
            "source_url": "https://ttja.ee/decisions/ee-03",
            "period_start": "2026-01-01",
            "period_end": "2026-06-30",
            "decision_date": "2026-09-15",
            "required_share_pct": 10.0,
            "observed_share_pct": 7.5,
            "exemption_status": "none",
        }
        shortfall = ee.check(base, as_of=date(2026, 12, 17))
        self.assertEqual(shortfall["compliance_status"], "shortfall")
        self.assertEqual(shortfall["gap_pct_points"], -2.5)
        self.assertEqual(shortfall["action"], "REVIEW")

        met = ee.check(dict(base, observed_share_pct=12.0), as_of=date(2026, 12, 17))
        self.assertEqual(met["compliance_status"], "met")
        self.assertEqual(met["gap_pct_points"], 2.0)

        exempt = ee.check(dict(base, exemption_status="granted"), as_of=date(2026, 12, 17))
        self.assertEqual(exempt["compliance_status"], "exempted_by_decision")

        incomplete = ee.check(
            dict(base, observed_share_pct=None, exemption_status="unknown"),
            as_of=date(2026, 12, 17),
        )
        self.assertEqual(incomplete["action"], "UNRESOLVED")
        self.assertIsNone(incomplete["compliance_status"])
        self.assertGreaterEqual(len(incomplete["confirm"]), 2)

        draft_basis = ee.check(
            dict(base, legal_stage="draft", commencement_date=None),
            as_of=date(2026, 12, 17),
        )
        self.assertEqual(draft_basis["action"], "WATCH")
        self.assertIsNone(draft_basis["compliance_status"])

        cmp_unres = ee.compare(base, dict(base, observed_share_pct=None), as_of=date(2026, 12, 17))
        self.assertEqual(cmp_unres["state"], "unresolved")
        self.assertNotIn("observed_delta_pct_points", cmp_unres)


if __name__ == "__main__":
    unittest.main()
