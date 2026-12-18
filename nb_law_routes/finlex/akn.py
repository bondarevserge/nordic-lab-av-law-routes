"""Read Finlex original and time-stamped consolidated AKN documents.

Dates describe the document or an explicit commencement tag. Even a dated,
in-force consolidation can contain several wordings of one provision.
"""

import re
from collections import Counter
from urllib.parse import unquote

from .model import Document, attr, sec_number, txt, xml
from .resolve import split_id


def dates(node):
    return {v.get("name"): v.get("date", "") for v in node.findall("FRBRdate")}


def ident(row):
    year, number = split_id(row["id"])
    return f"/akn/fi/act/{row['series']}/{year}/{number}/{row['language']}@{row['version']}"


def refid(path):
    m = re.search(r"/akn/fi/act/(?:statute|statute-consolidated)/(\d{4})/([0-9A-Za-z-]+)", path)
    return f"{m[2]}/{m[1]}" if m else ""


def references(doc, prop):
    for group in prop:
        for item in group.findall("./statuteReference"):
            path = attr(item, "ref", "href")
            doc.edges.append(
                (
                    group.tag,
                    refid(path),
                    path,
                    attr(item, "inForce/dateEntryIntoForce", "date"),
                    txt(item.find("noteEditorial")),
                )
            )
    for media in prop.findall(".//corrigenda//*"):
        if media.get("src") or media.get("href"):
            doc.attachments.append(
                ("correction", media.get("src") or media.get("href"), txt(media))
            )


def chapters(wrapper):
    def collect(node, chapter=""):
        if node.tag == "chapter":
            chapter = (
                re.sub(r"\s*(?:luku|kap\.)$", "", txt(node.find("num")), flags=re.I)
                .strip()
                .replace(" ", "")
            )
        if node.tag == "section":
            yield chapter, node
            return
        for child in node:
            yield from collect(child, chapter)

    return list(collect(wrapper))


def sections(doc, wrapper):
    entries = chapters(wrapper)
    if not entries:
        doc.add("text", txt(wrapper))
        return
    nums = [sec_number(txt(node.find("num"))) for chap, node in entries]
    by_num = Counter(nums)
    seen = Counter()
    if any(n and by_num[n] > 1 for n in nums):
        doc.notes.append("repeated printed section numbers")
    for j, ((ch, node), num) in enumerate(zip(entries, nums), 1):
        flags = []
        if not num:
            loc = f"ordinal:{j}"
            doc.notes.append("unprinted section number")
        else:
            loc = ("ch" + ch + " " if ch and by_num[num] > 1 else "") + "§" + num
        seen[loc] += 1
        if seen[loc] > 1:
            loc += "~" + str(seen[loc])
            flags.append("same printed number")
        if (
            node.find('.//hcontainer[@name="omission"]') is not None
            or node.find('.//p[@class="omission"]') is not None
        ):
            flags.append("omission marks")
        versions = sorted(
            {
                e.get("originalVersion", "").lstrip("@")
                for e in node.iter()
                if e.get("originalVersion")
            }
        )
        doc.add(
            loc,
            txt(node),
            txt(node.find("heading")),
            node.get("eId", ""),
            " ".join(versions),
            " | ".join(flags),
        )
    if sum(1 for elem in entries if txt(elem[1])) != len(entries):
        doc.notes.append("empty printed section")


def parse_akn(row, raw):
    root = xml(raw)
    act = root.find("act")
    if act is None or root.tag != "akomaNtoso":
        raise ValueError("Missing AKN act")
    meta = act.find("meta")
    prop = meta.find("proprietary")
    work = meta.find("identification/FRBRWork")
    expression = meta.find("identification/FRBRExpression")
    doc = Document(
        title=txt(act.find("preface//docTitle")), source_id=unquote(attr(expression, "FRBRuri"))
    )
    if doc.source_id != ident(row) or attr(work, "FRBRuri") != doc.source_id.rsplit("/", 1)[0]:
        raise ValueError("Wrong work, language or expression " + doc.source_id)
    if attr(expression, "FRBRlanguage", "language") not in ("", row["language"]):
        raise ValueError("Unexpected language")
    if not doc.title:
        doc.title = txt(act.find("preface"))
        doc.notes.append("title from preface")
    w = dates(work)
    x = dates(expression)
    doc.issued = w.get("dateIssued", "")
    doc.published = w.get("datePublished", "") or attr(
        prop, "statuteBookOfFinlandReference/date", "date"
    )
    doc.consolidated = x.get("dateConsolidated", "")
    doc.form = attr(prop, "typeStatute", "refersTo").strip("#")
    doc.start = attr(prop, "inForce/dateEntryIntoForce", "date")
    doc.end = attr(prop, "inForce/dateInForceEnd", "date")
    doc.inforce = attr(prop, "isInForce")
    if "dateIssuedGenerated" in w:
        doc.notes.append("generated issue date ignored")
    if prop.find("inForce/noteEditorial") is not None:
        doc.notes.append("commencement qualification")
    if prop.find("corrigenda") is not None:
        doc.notes.append("correction metadata")
    references(doc, prop)
    body = act.find("body")
    if body is None:
        raise ValueError("Missing body tag")
    if body.find('./hcontainer[@name="contentAbsent"]') is not None:
        doc.notes.append("contentAbsent")
        return doc
    for node in body.iter("img"):
        doc.attachments.append(("image", node.get("src", ""), node.get("alt", "")))
    if doc.attachments:
        doc.notes.append("separate media")
    for tag in ("statuteProvisionsWrapper", "statuteTextWrapper"):
        wrapper = body.find(f'./hcontainer[@name="{tag}"]')
        if wrapper is not None:
            sections(doc, wrapper)
    for n, annex in enumerate(body.findall('.//hcontainer[@name="attachment"]'), 1):
        if txt(annex):
            doc.add(f"annex:{n}", txt(annex), txt(annex.find("heading")), annex.get("eId", ""))
        else:
            doc.notes.append("non-text annex")
    law_units = len(doc.units)
    if not law_units:
        raise ValueError("No operative body or annex")
    for n, clause in enumerate(body.findall('.//hcontainer[@name="entryIntoForce"]'), 1):
        doc.add(f"entry:{n}", txt(clause), txt(clause.find("heading")), clause.get("eId", ""))
    for node in body.findall('./hcontainer[@name="entryIntoForceStart"]'):
        doc.add("entry-lead", txt(node))
    if act.find("preamble") is not None:
        doc.add("preamble", txt(act.find("preamble")))
    for r in body.findall(".//ref"):
        path = r.get("href", "")
        if "/government-proposal/" in path:
            doc.edges.append(("bill reference", txt(r), path, "", ""))
    return doc
