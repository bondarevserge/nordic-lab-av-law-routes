"""Parliamentary retrieval and bounded Nordic cross-checks."""

from datetime import datetime, timezone

from avlaw_routes import checks, denmark
from avlaw_routes.sources import require


def run(args, fetch):
    if args.command == "check":
        if args.country == "dk":
            require(not args.as_of, "--as-of is only for the Norwegian commencement example")
            return checks.denmark(fetch)
        return checks.norway(fetch, args.as_of or datetime.now(timezone.utc).date())
    if args.iris:
        require(not args.session, "A MERLIN reference supplies its own session")
        rows = denmark.by_article(fetch, args.iris)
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
