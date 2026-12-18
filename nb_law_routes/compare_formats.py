"""Optional cross-format check for Danish L 49. Requires Poppler pdftotext."""

import json
import re
import subprocess

from nb_law_routes.denmark import document, lookup, section, summary
from nb_law_routes.sources import Sources, norm, require


def pdf_body(raw):
    # The first operative pages exclude the later explanatory notes.
    result = subprocess.run(
        ["pdftotext", "-layout", "-f", "2", "-l", "4", "-", "-"],
        input=raw,
        capture_output=True,
        check=True,
        timeout=20,
    )
    text = result.stdout.decode("utf-8")
    text = re.sub(r"(?m)^2026/1 LS[FV] 49[ \t]+[0-9]+[ \t]*$", "", text)
    return norm(re.sub(r"[-\u00ad][ \t]*\r?\n[ \t]*", "", text).replace("\u00ad", ""))


def compare(fetch, row):
    result = {"record": summary(row), "stages": {}}
    for stage in ("introduced", "voted"):
        location, root = document(fetch, row, stage)
        url = location.removesuffix("/xml") + "/pdf"
        body = pdf_body(fetch(url))
        info = {"xml": location, "pdf": url, "pdf_pages": "2-4", "sections": {}}
        for key, expected in {"65a": 5, "73a": 4, "86a": 1}.items():
            clauses = section(root, key)
            direct = root.findall(f".//Paragraf[@localId='{key}']/Stk")
            require(len(clauses) == expected, f"Review count for {stage} § {key}")
            require(" ".join(clauses) in body, f"Review wording for {stage} § {key}")
            info["sections"][key] = {
                "direct_children": len(direct),
                "extracted": len(clauses),
                "sequence_found_in_pdf": True,
            }
        result["stages"][stage] = info
    return result


if __name__ == "__main__":
    sources = Sources()
    current = lookup(sources, session="20261", bill="L49")[0]
    other = lookup(sources, session="20231", bill="L49")[0]
    out = compare(sources, current)
    out["other_session"] = summary(other)
    out["sources"] = sources.manifest
    print(json.dumps(out, indent=2, ensure_ascii=False))
