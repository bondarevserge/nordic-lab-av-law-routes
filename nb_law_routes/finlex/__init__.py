"""Fetch exact Finnish legislative texts and verify specific bilingual passages."""

import re
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
from http.client import HTTPException
from urllib.parse import urlsplit
from xml.etree.ElementTree import ParseError

from nb_law_routes.rules import load_route
from nb_law_routes.sources import Sources, digest, require

from .akn import parse_akn
from .model import attr, txt, xml
from .pages import extract_blocks
from .resolve import api_root, versions

ALLOWED = {"www.finlex.fi", "opendata.finlex.fi"}


def list_versions(identifier, *, fetch=None):
    """List language-specific identifiers. Modification time is not an effective date."""
    fetch = Sources() if fetch is None else fetch
    entries, urls = versions(identifier, fetch)
    return dict(
        id=identifier,
        action="CANDIDATES" if entries else "NO_MATCH",
        warning="Use the version identifier verbatim. Read the commencement clauses separately.",
        versions=entries,
        queries=urls,
    )


def read_section(identifier, section, *, language="fin", version=None, original=False, fetch=None):
    """Read a published instrument or an explicit identifier from a version list."""
    require(language in ("fin", "swe"), "Choose fin or swe")
    require(original != (version is not None), "Choose --original or one explicit --version")
    require(
        isinstance(section, str) and re.fullmatch(r"[0-9]{1,5}[a-z]?", section),
        "Use the printed section number, for example 11 or 7a",
    )
    if version == "base":
        version = ""
    require(
        re.fullmatch(r"(?:[0-9]{8})?", version or ""),
        "Use a listed version, or base for an empty suffix",
    )
    series = "statute" if original else "statute-consolidated"
    url = api_root(identifier, series) + "/" + language + "%40" + (version or "")
    fetch = Sources() if fetch is None else fetch
    data = fetch(url)
    row = dict(id=identifier, language=language, series=series, version=version or "")
    doc = parse_akn(row, data)
    status = doc.validate()
    printed = re.compile(r"^(?:ch\S+ )?§" + re.escape(section) + r"(?:~\d+)?$")
    units = [asdict(v) for v in doc.units if printed.fullmatch(v.loc)]
    result = dict(
        action="TEXT" if len(units) == 1 else "REVIEW",
        url=url,
        expression=doc.source_id,
        title=doc.title,
        document_status=status,
        source_notes=doc.notes,
        section=section,
        sha256=sha256(data).hexdigest(),
        wordings=units,
        warning="Check amendments, commencement and transitional rules. A retrieved expression alone cannot establish applicability.",
    )
    if len(units) > 1:
        result["reason"] = "Multiple wordings or chapters. Do not use the first hit as a default."
    if not units:
        result["reason"] = "No text for this section in the requested expression."
    entries = [v for v in doc.units if v.loc.startswith("entry:")]
    if version:
        amendment = str(int(version[4:]))
        matched = [
            v
            for v in entries
            if re.match(r"^\d{1,2}\.\d{1,2}\." + version[:4] + "/" + amendment + r"\s*:", v.text)
        ]
        result["matching_entry_headings"] = [asdict(v) for v in matched]
        meta = xml(data).find("act/meta/identification/FRBRExpression")
        declared = attr(meta, "FRBRversionNumber")
        eli = attr(meta, "FRBRalias[@name='eli']")
        result["metadata"] = dict(
            declared_version=declared, eli=eli, consolidation_field=doc.consolidated
        )
        if declared != version or re.search(r"/ajantasa/2100-", eli):
            result.update(
                action="REVIEW", reason="Version metadata needs independent confirmation."
            )
    elif original:
        result["entry_clauses"] = [asdict(v) for v in entries]
    return result


def check_clause(item, raw):
    """Require the official text identity and the complete normalized passage to match."""
    if item["format"] == "akn":
        doc = xml(raw)
        ident = attr(doc, "act/meta/identification/FRBRExpression/FRBRuri")
        require(ident == item["identity"], "Unexpected AKN expression")
        sections = [s for s in doc.iter("section") if s.get("eId") == item["section_id"]]
        require(len(sections) == 1, "Ambiguous section")
        require(item["subsection"] >= 1, "Bad subsection")
        part = sections[0].findall("subsection")[item["subsection"] - 1]
        if item["point"] is not None:
            require(item["point"] >= 1, "Bad point number")
            part = part.findall("paragraph")[item["point"] - 1]
        body = txt(part)
    elif item["format"] == "finlex_page":
        candidates = {s for _, _, s in extract_blocks(raw) if digest(s) == item["clause_sha256"]}
        require(len(candidates) == 1, "Expected one matching passage on the Finlex page")
        body = candidates.pop()
    else:
        raise ValueError("Unsupported source format")
    require(
        digest(body) == item["clause_sha256"],
        "Passage changed or missing. Review the primary source.",
    )
    state = (
        "match" if sha256(raw).hexdigest() == item["source_sha256"] else "same_clause_new_response"
    )
    return state, body


def verify(*, fetch=None, show_text=False):
    """Reopen only the built-in route, once per URL. Never fetch URLs from user-supplied files."""
    fetch = Sources() if fetch is None else fetch
    results = []
    cache = {}
    errors = {}
    for name, item in load_route()["evidence"].items():
        for lang in ("fin", "swe"):
            link = item[lang]
            url = link["url"]
            entry = dict(reference=name, language=lang, locator=item["locator"], url=url)
            try:
                u = urlsplit(url)
                require(u.scheme == "https" and u.netloc in ALLOWED, "Not a Finlex endpoint")
                if url not in cache and url not in errors:
                    try:
                        cache[url] = fetch(url)
                    except (ValueError, HTTPException, OSError) as exc:
                        errors[url] = str(exc)
                if url in errors:
                    raise ValueError(errors[url])
                require(cache[url], "No source response")
                entry["result"], body = check_clause(link, cache[url])
                if show_text:
                    entry.update(wording=body, english_note=item["english"], web=link["web"])
            except (ValueError, KeyError, IndexError, AttributeError, TypeError, ParseError) as exc:
                entry.update(result="review", reason=str(exc))
            results.append(entry)
    counts = Counter(r["result"] for r in results)
    return dict(
        action="REVIEW" if counts["review"] else "MATCH",
        limitation="Pinned clauses only. Check separately for later enactments or a changed legal interpretation.",
        source="Finlex, Ministry of Justice of Finland. Whitespace normalized. English notes are editorial.",
        terms="https://www.finlex.fi/fi/ukk",
        counts=dict(counts),
        clauses=results,
    )
