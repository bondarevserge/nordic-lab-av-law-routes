"""All examples are local. A missing date is a decision input, not a retrieval failure."""

import json
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from nb_law_routes import RouteError, cli, compare, demo, evaluate, load_route, sources, validate

FIXED = dict(decision="2026-02-02", screening="2026-02-21")
AGENCY = "Taide- ja kulttuurivirasto / Konst- och kulturmyndigheten (Kuvi)"


def local(**facts):
    return evaluate(load_route(), dict(FIXED, **facts))["outputs"]


def invoke(argv):
    stream = StringIO()
    with (
        redirect_stdout(stream),
        patch.object(sources.Sources, "__call__", side_effect=AssertionError("Unexpected request")),
    ):
        status = cli.main(argv)
    return status, stream.getvalue()


class PermitTests(unittest.TestCase):
    def test_single_changed_input(self):
        result = demo.screening()
        self.assertEqual(result["fixed"], dict(FIXED, waiver="none"))
        self.assertEqual(result["vary"], "pending")
        self.assertEqual(result["alternatives"], ["2025-12-31", "2026-01-02"])
        self.assertEqual(result["outputs"]["authority"]["values"], [AGENCY, AGENCY])
        self.assertEqual(result["outputs"]["authority"]["state"], "same")
        for key in ("standard_permit_fee_eur", "permit_fee_due_eur"):
            self.assertEqual(result["outputs"][key]["values"], [165, 170])
            self.assertEqual(result["outputs"][key]["difference"], 5)

    def test_first_of_january_belongs_to_new_schedule(self):
        for day, fee in [
            ("2024-01-01", 165),
            ("2025-12-31", 165),
            ("2026-01-01", 170),
            ("2026-01-02", 170),
        ]:
            with self.subTest(pending=day):
                result = local(pending=day, waiver="none")
                self.assertEqual(result["standard_permit_fee_eur"]["value"], fee)
                self.assertIn("saving", result["standard_permit_fee_eur"]["refs"])
                self.assertEqual(result["authority"]["value"], AGENCY)

    def test_independent_grounds(self):
        out = local(pending="2025-12-31")
        authority = set(out["authority"]["refs"])
        amount = set(out["standard_permit_fee_eur"]["refs"])
        self.assertTrue({"transfer", "references"} <= authority)
        self.assertTrue({"old_tariff", "old_period", "saving", "new_period"} <= amount)
        self.assertFalse(authority & amount)

    def test_decision_date_cannot_replace_receipt(self):
        out = local(waiver="none")
        self.assertEqual(out["authority"]["value"], AGENCY)
        for key in ("standard_permit_fee_eur", "permit_fee_due_eur"):
            self.assertIsNone(out[key]["value"])
            self.assertIn("competent authority", out[key]["confirm"][0])
            self.assertIn("receipt", out[key]["confirm"][0])

    def test_eligibility_alone_is_insufficient(self):
        out = local(pending="2025-12-31")
        self.assertEqual(out["standard_permit_fee_eur"]["value"], 165)
        self.assertIsNone(out["permit_fee_due_eur"]["value"])
        self.assertIn("granted", out["permit_fee_due_eur"]["confirm"][0])

    def test_granted_waiver_changes_only_payment(self):
        for day, rate in [("2025-12-31", 165), ("2026-01-02", 170)]:
            out = local(pending=day, waiver="granted")
            self.assertEqual(out["standard_permit_fee_eur"]["value"], rate)
            self.assertEqual(out["permit_fee_due_eur"]["value"], 0)
            self.assertEqual(out["authority"]["value"], AGENCY)

    def test_comparison_never_equates_missing_values(self):
        sample = compare(load_route(), FIXED, "pending", ["2025-12-31", "2026-01-02"])
        out = sample["outputs"]["permit_fee_due_eur"]
        self.assertEqual(out["state"], "unresolved")
        self.assertNotIn("difference", out)

    def test_missing_or_outside_review_period(self):
        self.assertIsNone(evaluate(load_route(), {})["outputs"]["authority"]["value"])
        for d in ("2025-12-31", "2026-12-17", "2031-05-01"):
            self.assertIsNone(local(decision=d, screening=d)["authority"]["value"])
        self.assertIsNone(local(pending="2023-12-31")["standard_permit_fee_eur"]["value"])

    def test_consistency_and_unknown_inputs(self):
        for bad in [
            dict(pending="2026-02-03"),
            dict(pending="2025-02-29"),
            dict(pending="20260101"),
            dict(waiver="eligible"),
            dict(sent="2025-12-31"),
            dict(screening="2026-01-01"),
        ]:
            with self.subTest(bad=bad), self.assertRaises(RouteError):
                local(**bad)

    def test_invalid_comparison_is_refused(self):
        with self.assertRaises(RouteError):
            compare(load_route(), dict(FIXED, pending="2026-01-01"), "pending", ["a", "b"])
        with self.assertRaises(RouteError):
            compare(load_route(), FIXED, "pending", ["2026-01-01", "2026-01-01"])

    def test_distinct_language_locators(self):
        e = load_route()["evidence"]
        self.assertEqual(e["transfer"]["locator"], "511/2025 §7(8)")
        self.assertEqual(e["references"]["locator"], "511/2025 §7(11)")
        self.assertEqual(e["saving"]["locator"], "971/2025 §7(2)")
        self.assertEqual(e["old_waiver"]["fin"]["subsection"], 1)
        self.assertEqual(e["old_waiver"]["swe"]["subsection"], 2)
        for item in e.values():
            for language in ("fin", "swe"):
                self.assertEqual(len(item[language]["clause_sha256"]), 64)
                self.assertNotIn("wording", item[language])


class LocalReview(unittest.TestCase):
    def test_false_and_zero_cannot_be_the_same_outcome(self):
        route = load_route()
        route["outputs"]["permit_fee_due_eur"]["rules"][0]["value"] = False
        with self.assertRaisesRegex(RouteError, "Inconsistent outcome types"):
            validate(route)

    def test_domain_independent_route(self):
        # A synthetic, unrelated case. No network or assumption about Finnish authority names.
        ref = {
            "locator": "Example rule 4",
            "english": "Desk changes on 1 May.",
            "en": {"web": "https://example.org/rule"},
        }
        slot = {
            "requires": ["date"],
            "refs": ["desk"],
            "boundary": "Review the later rules.",
            "rules": [
                {
                    "when": {"date": ["2026-01-01", "2026-04-30"]},
                    "value": "A",
                    "reason": "Before May",
                    "refs": ["desk"],
                },
                {
                    "when": {"date": ["2026-05-01", "2026-12-31"]},
                    "value": "B",
                    "reason": "From May",
                    "refs": ["desk"],
                },
            ],
        }
        route = {
            "id": "synthetic",
            "schema": 1,
            "as_of": "2026-12-16",
            "question": "Which desk?",
            "scope": "Test only",
            "cautions": [],
            "scope_evidence": ["desk"],
            "inputs": {"date": {"kind": "date", "prompt": "Confirm the date."}},
            "outputs": {"destination": slot},
            "evidence": {"desk": ref},
        }
        result = compare(route, {}, "date", ["2026-04-30", "2026-05-01"])
        self.assertEqual(result["outputs"]["destination"]["values"], ["A", "B"])

    def test_bad_route_is_refused_before_evaluation(self):
        for problem in (
            "unknown_source",
            "missing_prompt",
            "bad_date",
            "overlap",
            "extra_condition",
            "non_secure_link",
        ):
            base = load_route()
            section = base["outputs"]["standard_permit_fee_eur"]
            if problem == "unknown_source":
                section["rules"][0]["refs"] = ["no-such-law"]
            elif problem == "missing_prompt":
                del base["inputs"]["pending"]["prompt"]
            elif problem == "bad_date":
                section["rules"][0]["when"]["pending"][0] = "2026-13-01"
            elif problem == "overlap":
                section["rules"].append(deepcopy(section["rules"][1]))
            elif problem == "extra_condition":
                section["rules"][0]["when"]["waiver"] = ["none", "none"]
            else:
                base["evidence"]["power"]["fin"]["web"] = "file:///invalid"
            with self.subTest(problem=problem), self.assertRaises(RouteError):
                validate(base)

    def test_duplicate_keys_are_not_silently_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "route.json"
            path.write_text('{"value":1,"value":2}', encoding="utf-8")
            with self.assertRaisesRegex(RouteError, "Duplicate"):
                load_route(path)

    def test_custom_local_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "route.json"
            route = load_route()
            route["id"] = "local-review"
            path.write_text(json.dumps(route), encoding="utf-8")
            status, raw = invoke(["review", str(path), "--fact", "decision=2026-02-02"])
            self.assertEqual(status, 0)
            self.assertEqual(json.loads(raw)["id"], "local-review")
            status, _ = invoke(["review", str(path), "--fact", "pending=a", "--fact", "pending=b"])
            self.assertEqual(status, 2)

    def test_demo_is_offline(self):
        status, out = invoke(["demo"])
        self.assertEqual(status, 0)
        for term in ("€165", "€170", "Kuvi", "DKK 3,000,000"):
            self.assertIn(term, out)
        status, raw = invoke(["demo", "dk", "--json"])
        self.assertEqual(status, 0)
        dk = json.loads(raw)["dk"]
        self.assertTrue(dk["hypothetical"])
        self.assertEqual(dk["status"], "REVIEW")
        self.assertEqual([x["investment_percent"] for x in dk["alternatives"]], [4.9, 5.1])

    def test_cli_missing_date(self):
        status, out = invoke(
            ["fi", "decide", "--decision", "2026-02-02", "--screening", "2026-02-21"]
        )
        self.assertEqual(status, 0)
        self.assertIsNone(json.loads(out)["outputs"]["standard_permit_fee_eur"]["value"])
