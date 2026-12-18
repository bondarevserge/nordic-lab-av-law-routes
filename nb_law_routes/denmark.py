"""Danish session-aware bill discovery. Each returned reference is a candidate."""

import json
import re
from urllib.parse import quote, urlsplit

from nb_law_routes.sources import Page, Review, norm, one, require, xml

ELI = "https://www.retsinformation.dk/eli"
ODA = "https://oda.ft.dk/api/Sag"
FT_PATH = re.compile(r"/samling/(\d{5})/lovforslag/l([1-9][0-9]{0,4})(?:/|$)", re.I)


def number(value):
    match = re.fullmatch(r"\s*L\s*([1-9][0-9]{0,4})\s*", str(value), re.I)
    require(match, "Expected a simple Danish L number, e.g. L 70")
    return int(match[1])


def ft_bill_refs(data):
    """Folketing bill references from explicit ft.dk links in a page. Prose is never parsed."""
    page = Page(data)
    out = set()
    for link in page.links:
        ref = parse_ft_url(link, strict=False)
        if ref:
            out.add(ref)
    return sorted(out)


def parse_ft_url(link, *, strict=True):
    """Return (session, bill) for an ft.dk bill URL, e.g. /samling/20231/lovforslag/L159/."""
    url = urlsplit(str(link).strip())
    ok = url.hostname in ("www.ft.dk", "ft.dk") and url.scheme in ("http", "https")
    m = FT_PATH.search(url.path) if ok else None
    if strict:
        require(m, "Expected an ft.dk bill URL such as https://www.ft.dk/samling/20231/lovforslag/L159/")
    return (m[1], int(m[2])) if m else None


def lookup(fetch, *, session=None, bill=None, title=None):
    require(bool(bill) != bool(title), "Supply either a bill or a title")
    if session is not None:
        require(re.fullmatch(r"\d{5}", session), "Use a five-digit Folketing session code")
    if bill:
        require(session, "Bill numbers are reused. Supply a parliamentary session")
        expr = f"nummer eq 'L {number(bill)}'"
    else:
        title = title.strip()
        require(4 <= len(title) <= 150, "Use 4–150 characters from a Danish title")
        escaped = title.replace("'", "''")
        expr = f"substringof('{escaped}',titel) eq true and nummerprefix eq 'L'"
    if session:
        expr += f" and Periode/kode eq '{session}'"
    url = ODA + "?$filter=" + quote(expr, safe="()") + "&$expand=Periode,Sagsstatus"
    result = json.loads(fetch(url))
    require(
        not result.get("odata.nextLink") and not result.get("@odata.nextLink"),
        "Query spans pages. Narrow your search",
    )
    rows = result["value"]
    require(isinstance(rows, list) and len(rows) <= 30, "Narrow your search")
    for row in rows:
        require(row["Periode"]["type"] == "samling", "Unexpected parliamentary period")
        if session:
            require(row["Periode"]["kode"] == session, "Mismatched parliamentary session")
        if bill:
            require(number(row["nummer"]) == number(bill), "Mismatched bill number")
        if title:
            require(title.casefold() in row["titel"].casefold(), "Mismatched bill title")
    if bill:
        one(rows, f"{session}/{bill}")
    return rows


def record(fetch, sag_id):
    """One Folketing case (Sag) straight from the ODA OData service."""
    require(re.fullmatch(r"[1-9][0-9]{0,7}", str(sag_id)), "Use a numeric ODA Sag id")
    data = json.loads(fetch(f"{ODA}({int(sag_id)})?$expand=Periode,Sagsstatus"))
    row = data.get("value", [data])[0] if isinstance(data.get("value"), list) else data
    require(str(row.get("id")) == str(int(sag_id)), "ODA returned a different case")
    require(row.get("Periode", {}).get("type") == "samling", "Unexpected parliamentary period")
    require(isinstance(row.get("Sagsstatus"), dict), "Case status not expanded")
    return row


def by_links(fetch, refs):
    """Resolve explicit (session, bill) pairs to ODA cases. Never guesses from prose."""
    require(0 < len(refs) <= 10, "No supported ft.dk bill links or too many links for one lookup")
    return [lookup(fetch, session=s, bill=f"L {b}")[0] for s, b in refs]


def same_title(fetch, seed):
    """Find peers by official title. Keep identities and source routes separate."""
    title = norm(seed["titel"])
    peers = lookup(fetch, title=title)
    return [
        r
        for r in peers
        if r["id"] != seed["id"] and norm(r["titel"]).casefold() == title.casefold()
    ]


def refiling_clues(seed, introduced):
    """Two lexical clues for a human reader. Never join records on a shared title."""
    year = int(seed["Periode"]["kode"][:4])
    bill = number(seed["nummer"])
    cite = f"Folketingstidende {year}-{year + 1}, tillæg A L {bill} som fremsat"
    s = norm(" ".join(introduced.itertext()))
    offset = s.find(cite)
    return {
        "citation_sought": cite,
        "found": offset >= 0,
        "nearby_refiling_phrase": offset >= 0
        and "genfremsættes hermed" in s[offset : offset + 2000].casefold(),
    }


def summary(row):
    status = row["Sagsstatus"]["status"]
    session = row["Periode"]["kode"]
    bill = row["nummer"]
    data = {
        "session": session,
        "bill": bill,
        "title": norm(row["titel"]),
        "status": status,
        "law": None,
        "record": f"{ODA}({int(row['id'])})?$expand=Periode,Sagsstatus",
    }
    no, date = row.get("lovnummer"), row.get("lovnummerdato")
    if status == "Stadfæstet":
        require(
            re.fullmatch(r"\d+", str(no)) and re.match(r"^\d{4}-\d{2}-\d{2}T", date or ""),
            "Missing law identity",
        )
        data["law"] = {
            "signed": date[:10],
            "number": str(no),
            "xml": f"{ELI}/lta/{date[:4]}/{no}/xml",
        }
    else:
        require(not no and not date, "Conflicting case status and law identity")
    return data


def document(fetch, row, stage):
    record = summary(row)
    session, n = record["session"], number(row["nummer"])
    if stage == "law":
        law = record["law"]
        require(law, "No confirmed law number in this Folketing record")
        url = law["xml"]
        matches = {"Number": law["number"], "Year": law["signed"][:4], "DiesSigni": law["signed"]}
        kind = "LOV"
    else:
        require(stage in ("introduced", "voted"), "Unknown stage")
        indicator, kind = ("2", "LSF") if stage == "introduced" else ("3", "LSV")
        key = f"{session}{indicator}L{n:05d}"
        url = f"{ELI}/ft/{key}/xml"
        matches = {
            "Number": str(n),
            "Year": session[:4],
            "ParliamentarySession": session[-1],
            "AccessionNumber": key,
        }
    root = xml(fetch(url))
    meta = root.find("Meta")
    require(
        meta is not None and meta.findtext("DocumentType", "").startswith(kind + " "),
        f"Wrong document class at {url}",
    )
    for key, expected in matches.items():
        require(meta.findtext(key) == expected, f"Wrong {key} at {url}")
    return url, root


def section(root, locator):
    require(re.fullmatch(r"[0-9]+[a-z]?", str(locator)), "Expected a single section ID")
    p = one(root.findall(f".//Paragraf[@localId='{locator}']"), f"§ {locator}")
    nodes = p.findall("Stk")
    parent = one((node for node in root.iter() if p in node), "section parent")
    # An inserted provision can place Stk. 2 onward next to the Paragraf,
    # inside the same AendringNyTekst. Stopping at </Paragraf> loses exceptions.
    for sibling in list(parent)[list(parent).index(p) + 1 :]:
        if sibling.tag in ("Paragraf", "ParagrafGruppe"):
            break
        if parent.tag == "AendringNyTekst":
            require(sibling.tag == "Stk", "Unexpected amendment structure")
            nodes.append(sibling)
        else:
            require(sibling.tag != "Stk", "Ambiguous sibling subsections")
            break
    for n, sub in enumerate(nodes, 1):
        label = norm(sub.findtext("Explicatus", ""))
        require(
            label == f"Stk. {n}." or (n == 1 and not label),
            f"Non-sequential subsections in § {locator}",
        )
    parts = [norm("".join(s.itertext())) for s in nodes]
    require(parts and all(parts), f"Missing text in § {locator}")
    return parts


def trace(fetch, row, locator=None):
    item = summary(row)
    if locator is None:
        return item
    item["sections"] = {}
    stages = ["introduced"]
    if item["status"] in ("3.beh./Vedtaget", "Stadfæstet") or "Forslaget blev vedtaget." in (
        row.get("afstemningskonklusion") or ""
    ):
        stages.append("voted")
    if item["law"]:
        stages.append("law")
    for stage in stages:
        try:
            url, root = document(fetch, row, stage)
            item["sections"][stage] = {
                "url": url,
                "section": locator,
                "parts": section(root, locator),
            }
        except Review as e:
            item["sections"][stage] = {"review": str(e)}
    return item
