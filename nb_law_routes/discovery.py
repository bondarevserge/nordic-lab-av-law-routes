"""Parliamentary retrieval and bounded Nordic cross-checks."""

from datetime import datetime, timezone

from nb_law_routes import checks, denmark
from nb_law_routes.countries import lv, se
from nb_law_routes.sources import require


def run(args, fetch):
    if args.command == "check":
        as_of = args.as_of or datetime.now(timezone.utc).date()
        if args.country != "no":
            require(not getattr(args, "direct_injection", False),
                    "--direct-injection is only for Norway (Lovvedtak 2 (2026-2027) § 57(4))")
        if args.country == "dk":
            require(not args.as_of, "--as-of does not apply to the Danish check")
            return checks.denmark(fetch)
        if args.country == "fi-1230":
            return checks.finland_investment_act(fetch, as_of)
        if args.country == "se":
            return se.check_live(fetch, as_of)
        if args.country == "lv":
            return lv.check_live(fetch, as_of)
        if getattr(args, "direct_injection", False):
            return checks.norway_direct_injection(fetch, as_of)
        return checks.norway(fetch, as_of)
    if args.ft_link:
        require(not args.session, "An ft.dk link supplies its own session")
        rows = denmark.by_links(fetch, [denmark.parse_ft_url(args.ft_link)])
    elif args.sag:
        rows = [denmark.record(fetch, args.sag)]
    else:
        rows = denmark.lookup(fetch, session=args.session, bill=args.bill, title=args.title)
    require(not args.section or len(rows) <= 5, "Narrow the search before retrieving texts")
    hits = [denmark.trace(fetch, r, args.section) for r in rows]
    if args.same_title:
        require(len(rows) == 1 and not args.title, "Start from one bill or a single linked bill")
        hits[0]["found_by"] = "seed"
        peers = denmark.same_title(fetch, rows[0])
        require(len(peers) <= 5, "More than five title matches. Review them individually")
        for peer in peers:
            item = denmark.trace(fetch, peer, args.section)
            item["found_by"] = "same-title candidate"
            url, intro = denmark.document(fetch, peer, "introduced")
            item["clues"] = {"url": url, **denmark.refiling_clues(rows[0], intro)}
            hits.append(item)
    partial = any(
        "review" in section for hit in hits for section in hit.get("sections", {}).values()
    )
    return {
        "action": "NO_MATCH" if not hits else ("PARTIAL" if partial else "CANDIDATES"),
        "hits": hits,
    }
