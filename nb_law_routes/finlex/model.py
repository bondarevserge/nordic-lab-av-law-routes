"""Units of evidence. A structural pass never decides applicability."""

import re
from collections import Counter
from dataclasses import dataclass, field
from xml.etree import ElementTree as ET

from nb_law_routes.sources import digest, norm


def xml(raw):
    if isinstance(raw, str):
        raw = raw.encode()
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("Unexpected DTD or entity")
    root = ET.fromstring(raw)
    for node in root.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
        attrs = {k.rsplit("}", 1)[-1]: v for k, v in node.attrib.items()}
        if len(attrs) != len(node.attrib):
            raise ValueError("Ambiguous attribute after namespace normalization")
        node.attrib = attrs
    return root


def txt(el):
    if el is None:
        return ""
    return norm(" ".join(el.itertext()))


def attr(root, path, attribute="value"):
    node = root.find(path)
    return node.get(attribute, "") if node is not None else ""


def iso_date(text):
    m = re.search(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b", text)
    if not m:
        return ""
    d, m, y = m.groups()
    return f"{y}-{int(m):02d}-{int(d):02d}"


def sec_number(s):
    m = re.fullmatch(r"(\d+)\s*([a-zA-Z]?)\s*§\.?", norm(s))
    if m:
        return m[1] + m[2].lower()
    return ""


@dataclass
class Fragment:
    loc: str
    text: str
    heading: str = ""
    anchor: str = ""
    versions: str = ""
    notes: str = ""


@dataclass
class Document:
    title: str = ""
    source_id: str = ""
    issued: str = ""
    published: str = ""
    consolidated: str = ""
    start: str = ""
    end: str = ""
    inforce: str = ""
    form: str = ""
    notes: list = field(default_factory=list)
    edges: list = field(default_factory=list)
    units: list = field(default_factory=list)
    attachments: list = field(default_factory=list)

    def add(self, loc, text, heading="", anchor="", versions="", notes=""):
        text = norm(text)
        if text:
            self.units.append(Fragment(loc, text, norm(heading), anchor, versions, notes))

    def summary(self):
        return dict(
            title=self.title,
            source_id=self.source_id,
            form=self.form,
            issued=self.issued,
            published=self.published,
            consolidated=self.consolidated,
            start=self.start,
            end=self.end,
            inforce=self.inforce,
            notes=" | ".join(dict.fromkeys(self.notes)),
            units=len(self.units),
            sections=sum("§" in x.loc for x in self.units),
            annexes=sum(x.loc.startswith("annex:") for x in self.units),
            chars=sum(len(x.text) for x in self.units),
            ocr_pages=sum(x.notes == "ocr" for x in self.units),
            text_sha256=digest("\n".join(x.loc + "\t" + x.text for x in self.units))
            if self.units
            else "",
        )

    def validate(self):
        if not self.source_id or not self.title.strip():
            raise ValueError("Missing work identity or title")
        if not self.units:
            if "contentAbsent" in self.notes:
                return "metadata_only"
            raise ValueError("No substantive text")
        keys = Counter(x.loc for x in self.units)
        if len(keys) != len(self.units) or "" in keys:
            raise ValueError("Ambiguous locator " + str([k for k in keys if keys[k] > 1][:4]))
        if sum(len(x.text) for x in self.units) < 30:
            raise ValueError("Insufficient text")
        if any("\ufffd" * 3 in x.text for x in self.units):
            raise ValueError("Broken Unicode")
        return "parsed"
