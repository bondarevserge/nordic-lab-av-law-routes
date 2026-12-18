"""Extract Finlex HTML evidence for the public administration provisions."""

import json
import re

from nb_law_routes.sources import norm


def next_text(data):
    """Decode the text payload on Finlex index pages. This never executes JavaScript."""
    s = data.decode("utf-8")
    items = []
    for x in re.findall(r'self\.__next_f\.push\((\[1,".*?"\])\)</script>', s, re.S):
        try:
            items.append(json.loads(x)[1])
        except ValueError:
            continue
    return "".join(items) if items else s.replace('\\"', '"')


def flight_items(raw):
    """Read text blocks and JSON references in the public HTML. Never execute page code."""
    data = next_text(raw).encode("utf8")
    pos = 0
    records = {}
    while pos < len(data):
        m = re.match(rb"([0-9a-f]+):(?:T([0-9a-f]+),)?", data[pos : pos + 40])
        if m:
            label = m[1].decode()
            pos += m.end()
            if m[2]:
                end = pos + int(m[2], 16)
                records[label] = data[pos:end].decode("utf8")
                pos = end
                continue
            end = data.find(b"\n", pos)
            if end < 0:
                end = len(data)
            if data[pos : pos + 1] in (b"[", b"{", b'"'):
                try:
                    records[label] = json.loads(data[pos:end])
                except ValueError:
                    pass
            pos = end + 1
        else:
            end = data.find(b"\n", pos)
            if end < 0:
                break
            pos = end + 1
    return records


def extract_blocks(raw):
    records = flight_items(raw)

    def render(node, path=()):
        if isinstance(node, str):
            match = re.fullmatch(r"\$L?([0-9a-f]+)", node)
            if match:
                ref = match[1]
                if ref in path or len(path) > 24:
                    raise ValueError("Circular or unusually deep page reference")
                return render(records.get(ref), path + (ref,))
            return "" if node.startswith("$") else node
        if isinstance(node, dict):
            return render(node.get("children"), path)
        if isinstance(node, list):
            if len(node) > 3 and node[0] == "$":
                return render(node[3], path)
            return "".join(render(n, path) for n in node)
        return ""

    for ref, node in records.items():
        if not (
            isinstance(node, list) and len(node) > 3 and node[0] == "$" and isinstance(node[1], str)
        ):
            continue
        if node[1] not in ("p", "h2", "h3", "h4", "h5", "h6", "li", "tr", "td", "th"):
            continue
        if "highlightable" not in str(node) and "bodyText" not in str(node):
            continue
        text = norm(render(node))
        if text:
            yield ref, node[1], text
