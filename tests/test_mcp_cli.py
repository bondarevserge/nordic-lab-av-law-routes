"""MCP stdio server, CLI and alias package. Offline; the stdio test spawns a subprocess."""

import json
import os
import re
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from nb_law_routes import __version__, cli, mcp_server

ROOT = Path(__file__).resolve().parent.parent
TOOLS = {"verify_citation", "check_country_route", "trace_implementing_lineage",
         "decide_transition", "heal_legal_link", "run_benchmark"}


def call(name, arguments, mid=1):
    resp = mcp_server.handle({"jsonrpc": "2.0", "id": mid, "method": "tools/call",
                              "params": {"name": name, "arguments": arguments}})
    return resp["result"], json.loads(resp["result"]["content"][0]["text"])


class McpHandleTests(unittest.TestCase):
    def test_initialize_negotiates_version(self):
        r = mcp_server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                               "params": {"protocolVersion": "2025-03-26"}})
        self.assertEqual(r["result"]["protocolVersion"], "2025-03-26")
        self.assertIn("tools", r["result"]["capabilities"])
        r = mcp_server.handle({"jsonrpc": "2.0", "id": 2, "method": "initialize",
                               "params": {"protocolVersion": "1999-01-01"}})
        self.assertEqual(r["result"]["protocolVersion"], mcp_server.PROTOCOL_VERSIONS[0])

    def test_notification_gets_no_reply(self):
        self.assertIsNone(mcp_server.handle({"jsonrpc": "2.0",
                                             "method": "notifications/initialized"}))

    def test_tools_list_has_six_tools_with_schemas(self):
        r = mcp_server.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
        tools = r["result"]["tools"]
        self.assertEqual({t["name"] for t in tools}, TOOLS)
        for t in tools:
            self.assertEqual(t["inputSchema"]["type"], "object")
            self.assertTrue(t["description"])

    def test_unknown_method_and_tool(self):
        r = mcp_server.handle({"jsonrpc": "2.0", "id": 4, "method": "nope"})
        self.assertEqual(r["error"]["code"], -32601)
        r = mcp_server.handle({"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                               "params": {"name": "nope"}})
        self.assertEqual(r["error"]["code"], -32602)
        r = mcp_server.handle({"id": 6, "method": "ping"})
        self.assertEqual(r["error"]["code"], -32600)

    def test_verify_citation_offline(self):
        res, out = call("verify_citation", {"citation": "Directive (EU) 2019/790 art. 15"})
        self.assertFalse(res["isError"])
        self.assertEqual(out["candidates"][0]["id"], "32019L0790")

    def test_check_country_route_offline_does_not_invent(self):
        _, out = call("check_country_route", {"country": "dk"})
        self.assertEqual(out["action"], "NOT_RUN")

    def test_lineage_tool(self):
        _, out = call("trace_implementing_lineage", {"celex": "32018L1808",
                                                     "as_of": "2026-12-18"})
        self.assertEqual(out["celex"], "32018L1808")
        self.assertIn("DK", out["countries"])

    def test_transition_tool_abstains(self):
        _, out = call("decide_transition", {"rule": "fi-511-2025-permit-fee",
                                            "as_of": "2026-12-18"})
        self.assertEqual(out["action"], "ABSTAIN")

    def test_heal_tool_offline(self):
        _, out = call("heal_legal_link", {"url": "https://lagen.nu/2010:696"})
        self.assertEqual(out["proposed"], "https://data.riksdagen.se/dokument/sfs-2010-696.html")

    def test_benchmark_tool(self):
        _, out = call("run_benchmark", {})
        self.assertEqual(out["summary"]["system_passed"], out["summary"]["cases"])

    def test_bad_arguments_are_tool_errors_not_crashes(self):
        res, out = call("trace_implementing_lineage", {"celex": "not-a-celex"})
        self.assertTrue(res["isError"])
        self.assertEqual(out["action"], "REVIEW")


class McpStdioTests(unittest.TestCase):
    def run_server(self, module, lines):
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        proc = subprocess.run([sys.executable, "-m", module, "mcp"], input="\n".join(lines) + "\n",
                              capture_output=True, text=True, timeout=60, cwd=ROOT, env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return [json.loads(x) for x in proc.stdout.splitlines() if x.strip()]

    def test_full_session_over_stdio(self):
        msgs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                        "clientInfo": {"name": "test", "version": "0"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "decide_transition",
                        "arguments": {"rule": "dk-615-2024", "facts": {"event_date": "2024-07-01"},
                                      "as_of": "2026-12-18"}}},
        ]
        out = self.run_server("nb_law_routes", [json.dumps(m) for m in msgs] + ["not json"])
        self.assertEqual([r.get("id") for r in out], [1, 2, 3, None])
        self.assertEqual(out[0]["result"]["serverInfo"]["version"], __version__)
        self.assertEqual(len(out[1]["result"]["tools"]), 6)
        payload = json.loads(out[2]["result"]["content"][0]["text"])
        self.assertEqual(payload["action"], "APPLY_NEW_REGIME")
        self.assertEqual(out[3]["error"]["code"], -32700)

    def test_alias_module_serves_too(self):
        out = self.run_server("avlaw_routes",
                              [json.dumps({"jsonrpc": "2.0", "id": 9, "method": "ping"})])
        self.assertEqual(out, [{"jsonrpc": "2.0", "id": 9, "result": {}}])


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        buf = StringIO()
        with redirect_stdout(buf):
            code = cli.main(argv)
        return code, buf.getvalue()

    def test_every_subcommand_help_renders(self):
        parser = cli.build_parser() if hasattr(cli, "build_parser") else None
        names = ["find", "check", "lineage", "transition", "heal-links", "cite", "radar",
                 "probe", "benchmark", "mcp", "lv-parse", "snapshot", "urls"]
        for name in names:
            with self.subTest(name=name):
                with self.assertRaises(SystemExit) as cm, redirect_stdout(StringIO()):
                    cli.main([name, "--help"])
                self.assertEqual(cm.exception.code, 0)
        del parser

    def test_lineage_cli_offline(self):
        code, out = self.run_cli(["lineage", "--celex", "32019L0789", "--as-of", "2026-12-18"])
        self.assertEqual(code, 0)
        self.assertIn("32019L0789", out)

    def test_transition_cli(self):
        code, out = self.run_cli(["transition", "fi-511-2025-permit-fee",
                                  "--application-date", "2025-11-03",
                                  "--decision-date", "2026-02-01", "--as-of", "2026-12-18"])
        self.assertEqual(json.loads(out)["action"], "APPLY_OLD_REGIME")

    def test_cite_cli(self):
        code, out = self.run_cli(["cite", "SFS 2026:1903"])
        self.assertEqual(json.loads(out)["candidates"][0]["id"], "2026:1903")

    def test_heal_links_offline(self):
        code, out = self.run_cli(["heal-links",
                                  "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32019L0789"])
        self.assertIn("publications.europa.eu/resource/celex/32019L0789", out)


class AliasAndHygieneTests(unittest.TestCase):
    def test_alias_is_same_module(self):
        import avlaw_routes
        import avlaw_routes.checks
        import nb_law_routes.checks
        self.assertIs(avlaw_routes.checks, nb_law_routes.checks)
        self.assertEqual(avlaw_routes.__version__, __version__)

    def test_no_secondary_database_names_in_code(self):
        pat = re.compile(r"merlin\.obs|opus\.obs|\bOPUS\b|\bMerlin\b|\bIRIS\b")
        for path in list((ROOT / "nb_law_routes").rglob("*.py")) + list(
                (ROOT / "nb_law_routes").rglob("*.json")):
            with self.subTest(path=path.name):
                self.assertIsNone(pat.search(path.read_text(encoding="utf-8")))

    def test_license_file_present(self):
        self.assertTrue((ROOT / "LICENSE").exists())


if __name__ == "__main__":
    unittest.main()
