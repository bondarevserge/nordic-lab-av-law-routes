"""Command line for source checks and local decisions."""

import argparse
import json
import sys
from datetime import date
from http.client import HTTPException
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from . import __version__, demo, discovery, finlex
from .rules import RouteError, compare, evaluate, load_route
from .sources import Sources


def parser():
    p = argparse.ArgumentParser(
        prog="avlaw",
        description="Nordic Lab: AV Law Routes. Check the sources behind an audiovisual law decision.",
        epilog="Start offline with 'avlaw demo'. Live lookups send public references to the named sources.",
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
        "find", help="Trace a Danish bill from IRIS, its number or its title (live)"
    )
    by = trace.add_mutually_exclusive_group(required=True)
    by.add_argument("--iris", help="MERLIN article ID with Danish parliamentary links")
    by.add_argument("--bill", help="Danish bill number such as L70")
    by.add_argument("--title", help="Public Danish title fragment")
    trace.add_argument("--session", help="Folketing session such as 20231")
    trace.add_argument("--section", help="Section number such as 4")
    trace.add_argument(
        "--same-title", action="store_true", help="Check same-title candidates for refiling"
    )
    check = commands.add_parser(
        "check", help="Reopen the reviewed Danish or Norwegian sources (live)"
    )
    check.add_argument("country", choices=["dk", "no"])
    check.add_argument(
        "--as-of", type=date.fromisoformat, help="Norway only. Compare to the commencement order"
    )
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
    return discovery.run(args, fetch)


def main(argv=None):
    p = parser()
    args = p.parse_args(argv)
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
