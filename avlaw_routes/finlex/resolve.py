"""Exact Finlex identifiers and cursor-based version discovery."""

import json
import re
from urllib.parse import quote, unquote, urlencode

WEB = "https://www.finlex.fi/fi/lainsaadanto"
AKN = "https://opendata.finlex.fi/finlex/avoindata/v1/akn/fi"


def split_id(identifier):
    match = re.fullmatch(r"([0-9]+(?:-[0-9]+)?[a-z]?)/([0-9]{4})", identifier)
    if not match:
        raise ValueError("Expected number/year")
    no, year = match.groups()
    if identifier == "39/1889":
        no = "39-001"
    return year, no


def api_root(identifier, series):
    year, no = split_id(identifier)
    return f"{AKN}/act/{series}/{year}/{no}"


def official_page(identifier, form="statute-consolidated", lang="fin", version=""):
    y, n = split_id(identifier)
    fi = lang == "fin"
    base = WEB if fi else "https://www.finlex.fi/sv/lagstiftning"
    if form == "statute":
        base += "/saadoskokoelma" if fi else "/forfattningssamling"
    link = base + "/" + y + "/" + n
    if form == "statute-consolidated" and version:
        link += ("/muutoshistoria/" if fi else "/andringshistorik/") + version
    return link


def versions(identifier, get):
    y, n = split_id(identifier)
    url = (
        AKN
        + "/act/statute-consolidated/list?"
        + urlencode(dict(format="json", limit=10, documentNumber=n, startYear=y, endYear=y))
    )
    base = api_root(identifier, "statute-consolidated") + "/"
    entries = []
    seen = set()
    cursor = ""
    pages = []
    while True:
        if len(pages) >= 100:
            raise ValueError("Version list exceeds 100 pages. Inspect the official catalogue.")
        page = url + cursor
        pages.append(page)
        data = get(page)
        if not data:
            raise ValueError("List unavailable " + page)
        batch = json.loads(data)
        if not isinstance(batch, list):
            raise ValueError("Unexpected list " + page)
        for msg in batch:
            uri = unquote(msg["akn_uri"])
            if not uri.startswith(base):
                raise ValueError("Mismatched ID " + uri)
            if uri in seen:
                raise ValueError("Repeated cursor entry " + uri)
            seen.add(uri)
            lv = uri[len(base) :]
            lang, ver = lv.split("@", 1)
            if lang in ("fin", "swe") and msg.get("status") != "DELETED":
                entries.append(
                    {
                        "lang": lang,
                        "version": ver,
                        "xml": base + lang + "%40" + ver,
                        "modified": msg["modified"],
                    }
                )
        if len(batch) < 10:
            break
        tail = unquote(batch[-1]["akn_uri"])
        cursor = "&lastSeen=" + quote("/akn/" + tail.split("/akn/")[1], safe="/@")
    return entries, pages
