"""Command line for source checks and local decisions."""

import argparse
import json
import sys
from datetime import date
from http.client import HTTPException
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from . import (__version__, benchmark, countries, demo, discovery, finlex, gazette_radar,
               lineage, link_healer, live, mcp_server, transition)
from .rules import RouteError, compare, evaluate, load_route
from .sources import Sources


def parser():
    p = argparse.ArgumentParser(
        prog="nb-law-routes",
        description="Nordic-Baltic Law Routes. Check the official sources behind an audiovisual "
        "law decision. Not legal advice; not an assessment of transposition.",
        epilog="Start offline with 'demo' or 'benchmark'. Live commands send public references "
        "to the named official sources.",
    )
    p.add_argument("--version", action="version", version="%(prog)s " + __version__)
    commands = p.add_subparsers(dest="command", required=True)
    example = commands.add_parser("demo", help="Show two decisions offline")
    example.add_argument("country", nargs="?", choices=["fi", "dk"])
    example.add_argument("--json", action="store_true", help="Print structured examples")
    fi = commands.add_parser(
        "fi", help="Check a Finnish case or retrieve an exact Finlex expression"
    )
    group = fi.add_subparsers(dest="action", required=True)
    for name, text in [
        ("compare", "Change only the legally pending date in the example (offline)"),
        ("decide", "Use your confirmed facts for the special-event permit (offline)"),
    ]:
        opt = group.add_parser(name, help=text)
        opt.add_argument(
            "--evidence",
            action="store_true",
            help="Include full source references, fingerprints and English notes",
        )
        if name == "decide":
            opt.add_argument("--decision", help="Decision date, YYYY-MM-DD")
            opt.add_argument("--screening", help="Screening date, YYYY-MM-DD")
            opt.add_argument(
                "--pending", help="When the initiating document legally became pending"
            )
            opt.add_argument("--waiver", choices=["none", "granted"], help="Omit unless known")
    verify = group.add_parser(
        "verify", help="Reopen and check each pinned bilingual clause on Finlex (live)"
    )
    verify.add_argument(
        "--show-text",
        action="store_true",
        help="Show matching source wording alongside English notes",
    )
    versions = group.add_parser(
        "versions", help="List official version identifiers by language (live)"
    )
    versions.add_argument("id", help="Statute or decree number/year")
    read = group.add_parser(
        "read", help="Fetch all occurrences of a numbered section in one expression (live)"
    )
    read.add_argument("id", help="Statute or decree number/year")
    read.add_argument("section", help="Section number, for example 11 or 7a")
    read.add_argument("--language", choices=["fin", "swe"], default="fin")
    choice = read.add_mutually_exclusive_group(required=True)
    choice.add_argument("--original", action="store_true", help="Published instrument")
    choice.add_argument(
        "--version", help="Consolidated version from fi versions. Use base for an empty suffix"
    )
    trace = commands.add_parser(
        "find", help="Trace a Danish bill from an ft.dk link, ODA case id, number or title (live)"
    )
    by = trace.add_mutually_exclusive_group(required=True)
    by.add_argument("--ft-link", help="ft.dk bill URL such as .../samling/20231/lovforslag/L159/")
    by.add_argument("--sag", help="Folketing ODA case id such as 98113")
    by.add_argument("--bill", help="Danish bill number such as L70 (needs --session)")
    by.add_argument("--title", help="Public Danish title fragment")
    trace.add_argument("--session", help="Folketing session such as 20231")
    trace.add_argument("--section", help="Section number such as 4")
    trace.add_argument(
        "--same-title", action="store_true", help="Check same-title candidates for refiling"
    )
    check = commands.add_parser("check", help="Reopen reviewed official sources (live)")
    check.add_argument("country", choices=["dk", "no", "se", "lv", "fi-1230"])
    check.add_argument(
        "--as-of",
        type=date.fromisoformat,
        help="Point in time for NO, SE and FI 1230/2026 (YYYY-MM-DD)",
    )
    check.add_argument(
        "--direct-injection",
        action="store_true",
        help="Norway only. Check Lovvedtak 2 (2026-2027) \u00a757(4) direct-injection wording",
    )
    lin = commands.add_parser(
        "lineage", help="Implementing-measure and commencement lineage of an EU act (offline; "
        "--live adds the CELLAR check)")
    lin.add_argument("--celex", required=True, help="CELEX number such as 32018L1808")
    lin.add_argument("--as-of", help="YYYY-MM-DD")
    lin.add_argument("--country", action="append", help="DK, FI, NO, SE, LV, LT or EE")
    lin.add_argument("--lang", action="append", choices=["en", "fr"])
    lin.add_argument("--live", action="store_true")
    tr = commands.add_parser(
        "transition", help="Which regime applies at a date, or whether a report is due (offline)")
    tr.add_argument("rule", help="Preset: " + ", ".join(sorted(transition.PRESETS)))
    for name in transition.DATE_FACTS:
        tr.add_argument("--" + name.replace("_", "-"), dest=name, help="YYYY-MM-DD")
    tr.add_argument("--as-of", help="YYYY-MM-DD")
    tr.add_argument("--question", choices=["regime", "reporting"], default="regime")
    heal = commands.add_parser(
        "heal-links", help="Detect false-200, WAF 202 and archive-stub links (offline; --live "
        "checks bodies)")
    heal.add_argument("url", nargs="+")
    heal.add_argument("--live", action="store_true")
    heal.add_argument("--no-robots", dest="robots", action="store_false",
                      help="Do not read robots.txt (it is respected by default)")
    cite = commands.add_parser("cite", help="Resolve a citation to persistent official addresses")
    cite.add_argument("citation")
    radar = commands.add_parser(
        "radar", help="Report legislative stage changes with verbatim evidence (live)")
    radar.add_argument("--state", default=gazette_radar.STATE_FILE)
    radar.add_argument("--budget", type=int, default=gazette_radar.BUDGET_SECONDS,
                       help="Wall-clock budget in seconds (default 300)")
    commands.add_parser("probe", help="Probe every official endpoint and record status (live)")
    bench = commands.add_parser("benchmark", help="Run benchmark v2, 8 statutory traps (offline)")
    bench.add_argument("--format", choices=["json", "markdown"], default="json")
    commands.add_parser("mcp", help="Serve the MCP tools over stdio (JSON-RPC 2.0)")
    lvp = commands.add_parser("lv-parse", help="Parse a saved likumi.lv HTML page (offline)")
    lvp.add_argument("file")
    snap = commands.add_parser(
        "snapshot", help="Verify a saved Tier 2 export from e-TAR (LT) or Riigi Teataja (EE)")
    snap.add_argument("country", choices=["lt", "ee"])
    snap.add_argument("file")
    snap.add_argument("--sha256", help="Expected SHA-256 of the saved file")
    snap.add_argument("--source-url")
    snap.add_argument("--retrieved-on", help="YYYY-MM-DD")
    urls = commands.add_parser(
        "urls", help="Build official live-source URLs for SE, LV, LT or EE (offline)"
    )
    urls.add_argument("country", choices=["se", "lv", "lt", "ee"])
    urls.add_argument("--id", help="Instrument ID (SFS for SE, likumi ID for LV, TAR ID for LT, RT ID for EE)")
    tool = commands.add_parser(
        "review", help="Evaluate one local JSON route without network access"
    )
    tool.add_argument("file")
    tool.add_argument("--fact", action="append", default=[], metavar="NAME=VALUE")
    tool.add_argument("--evidence", action="store_true")
    return p


def run(args, fetch):
    if args.command == "demo":
        data = {}
        text = []
        if args.country in ("dk", None):
            data["dk"] = demo.title_review()
            text.append(demo.render_dk(data["dk"]))
        if args.country in ("fi", None):
            data["fi"] = demo.screening()
            text.append(demo.render_fi(data["fi"]))
        return data if args.json else "\n\n".join(text)
    if args.command == "review":
        facts = {}
        for pair in args.fact:
            key, sep, value = pair.partition("=")
            if not sep or not key or key in facts:
                raise RouteError("Provide each fact once as NAME=VALUE")
            facts[key] = value
        return evaluate(load_route(args.file), facts, evidence=args.evidence)
    if args.command == "fi":
        if args.action == "verify":
            return finlex.verify(fetch=fetch, show_text=args.show_text)
        if args.action == "versions":
            return finlex.list_versions(args.id, fetch=fetch)
        if args.action == "read":
            return finlex.read_section(
                args.id,
                args.section,
                language=args.language,
                version=args.version,
                original=args.original,
                fetch=fetch,
            )
        route = load_route()
        if args.action == "compare":
            return compare(route, **route["example"], evidence=args.evidence)
        facts = {k: v for k, v in vars(args).items() if k in route["inputs"] and v is not None}
        return evaluate(route, facts, evidence=args.evidence)
    if args.command == "urls":
        if args.country == "se":
            return countries.se.resolve(args.id or "2026:1903")
        if args.country == "lv":
            return countries.lv.resolve(likumi_id=args.id)
        if args.country == "lt":
            return countries.lt.resolve(tar_id=args.id)
        return countries.ee.resolve(rt_id=args.id)
    if args.command == "lineage":
        return lineage.lineage(args.celex, as_of=args.as_of, countries=args.country,
                               fetch=fetch if args.live else None,
                               languages=tuple(args.lang or ["en"]))
    if args.command == "transition":
        facts = {k: getattr(args, k) for k in transition.DATE_FACTS if getattr(args, k)}
        return transition.decide_transition(args.rule, facts, as_of=args.as_of,
                                            question=args.question)
    if args.command == "heal-links":
        if args.live:
            fetch.robots = args.robots
            get = link_healer.sources_get(fetch)
            results = [link_healer.heal(u, get) for u in args.url]
        else:
            results = [link_healer.propose(u) for u in args.url]
        return {"action": "HEALED" if args.live else "PROPOSED", "links": results}
    if args.command == "cite":
        return link_healer.resolve_citation(args.citation)
    if args.command == "radar":
        fetch.robots = True
        return dict(action="RADAR", **gazette_radar.run(fetch, state_path=args.state,
                                                         budget=args.budget))
    if args.command == "probe":
        return live.probe(fetch)
    if args.command == "lv-parse":
        with open(args.file, "rb") as fh:
            return countries.lv.parse_likumi_html(fh.read())
    if args.command == "snapshot":
        with open(args.file, "rb") as fh:
            raw = fh.read()
        mod = countries.lt if args.country == "lt" else countries.ee
        return mod.parse_statute_snapshot(raw, expected_sha256=args.sha256,
                                          source_url=args.source_url,
                                          retrieved_on=args.retrieved_on)
    return discovery.run(args, fetch)


def main(argv=None):
    p = parser()
    args = p.parse_args(argv)
    if args.command == "mcp":
        return mcp_server.main()
    if args.command == "benchmark":
        return benchmark.main(["--format", args.format])
    fetch = Sources()
    try:
        result = run(args, fetch)
    except (
        OSError,
        HTTPException,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        ParseError,
        BadZipFile,
        RuntimeError,
    ) as exc:
        result = dict(action="UNRESOLVED", error=f"{type(exc).__name__} {exc}")
    if isinstance(result, str):
        print(result)
        return 0
    if fetch.manifest:
        result["sources"] = fetch.manifest
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if result.get("action") in {"UNRESOLVED", "PARTIAL"}:
        return 2
    if args.command == "fi" and result.get("action") == "REVIEW":
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
