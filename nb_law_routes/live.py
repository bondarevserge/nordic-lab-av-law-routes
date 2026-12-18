"""Registry of the official endpoints the live checks use, and a polite reachability probe.

The probe records what actually happened for each endpoint (HTTP status, bytes, SHA-256)
or why it failed (blocked by a proxy, timeout, HTTP error). It never turns a failure into
a pass and never substitutes a fixture for a live answer.
"""

from datetime import datetime, timezone

from .sources import Review, Sources, classify_error, sha256_bytes

JSON = {"Accept": "application/json"}
HTML_EN = {"Accept": "text/html, application/xhtml+xml", "Accept-Language": "en"}
HTML_FR = {"Accept": "text/html, application/xhtml+xml", "Accept-Language": "fr"}

ENDPOINTS = [
    ("dk_oda_l70_96448", "https://oda.ft.dk/api/Sag(96448)?$expand=Periode,Sagsstatus", JSON),
    ("dk_oda_l159_98113", "https://oda.ft.dk/api/Sag(98113)?$expand=Periode,Sagsstatus", JSON),
    ("dk_retsinformation_615_xml", "https://www.retsinformation.dk/eli/lta/2024/615/xml", {}),
    ("dk_slks_kulturbidrag", "https://slks.dk/omraader/medier-og-tech/kulturbidraget/", {}),
    ("no_lovdata_lov_2025_02_28_2", "https://lovdata.no/dokument/LTI/lov/2025-02-28-2", {}),
    ("no_lovdata_for_2026_11_27_2510",
     "https://lovdata.no/dokument/LTI/forskrift/2026-11-27-2510", {}),
    ("no_lovdata_for_2026_11_27_2523",
     "https://lovdata.no/dokument/LTI/forskrift/2026-11-27-2523", {}),
    ("no_stortinget_sak_200243",
     "https://data.stortinget.no/eksport/sak?sakid=200243&format=json", JSON),
    ("fi_finlex_1230_akn_fin",
     "https://opendata.finlex.fi/finlex/avoindata/v1/akn/fi/act/statute/2026/1230/fin@", {}),
    ("fi_finlex_1230_akn_swe",
     "https://opendata.finlex.fi/finlex/avoindata/v1/akn/fi/act/statute/2026/1230/swe@", {}),
    ("se_riksdagen_list_2026_1903",
     "https://data.riksdagen.se/dokumentlista/?doktyp=sfs&sok=2026%3A1903&utformat=json", JSON),
    ("se_sfs_pdf_2026_1903", "https://www.svenskforfattningssamling.se/sites/default/files/"
     "sfs/2026-11/SFS2026-1903.pdf", {}),
    ("se_riksdagen_sfs_1991_1469", "https://data.riksdagen.se/dokument/sfs-1991-1469.html", {}),
    ("se_riksdagen_sfs_2010_696", "https://data.riksdagen.se/dokument/sfs-2010-696.html", {}),
    ("se_prop_2025_26_59", "https://www.riksdagen.se/sv/dokument-och-lagar/dokument/"
     "proposition/tillganglighetskrav-for-vissa-medier_hd0359/html/", {}),
    ("lv_likumi_214039", "https://likumi.lv/ta/id/214039", {}),
    ("lt_etar_portal", "https://www.e-tar.lt/portal/lt/index", {}),
    ("ee_riigiteataja", "https://www.riigiteataja.ee/", {}),
    ("eu_cellar_32018L1808_en", "https://publications.europa.eu/resource/celex/32018L1808",
     HTML_EN),
    ("eu_cellar_32018L1808_fr", "https://publications.europa.eu/resource/celex/32018L1808",
     HTML_FR),
    ("eu_cellar_32019L0789_en", "https://publications.europa.eu/resource/celex/32019L0789",
     HTML_EN),
    ("eu_cellar_32019L0790_en", "https://publications.europa.eu/resource/celex/32019L0790",
     HTML_EN),
    ("eu_cellar_32019L0882_en", "https://publications.europa.eu/resource/celex/32019L0882",
     HTML_EN),
    ("eu_cellar_32024R1083_en", "https://publications.europa.eu/resource/celex/32024R1083",
     HTML_EN),
    ("eu_eurlex_32018L1808_html",
     "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32018L1808", {}),
    ("echr_hudoc_public_001_155105", "https://hudoc.echr.coe.int/eng?i=001-155105", {}),
    ("echr_hudoc_conversion_001_155105", "https://hudoc.echr.coe.int/app/conversion/docx/html/"
     "body?library=ECHR&id=001-155105", {}),
]


def probe(sources=None, endpoints=None):
    sources = sources or Sources()
    rows = []
    for key, url, headers in endpoints or ENDPOINTS:
        row = {"id": key, "url": url,
               "checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        try:
            resp = sources.response(url, headers=headers or None, accept_status=None)
            result = {200: "REACHED", 202: "CHALLENGE_202"}.get(resp.status, f"HTTP_{resp.status}")
            row.update(result=result, status=resp.status, bytes=len(resp.body),
                       sha256=sha256_bytes(resp.body),
                       final_url=resp.final_url)
            if resp.status == 202:
                row["note"] = "HTTP 202: bot challenge, not a document"
        except (OSError, Review, ValueError) as exc:
            info = classify_error(exc)
            row.update(result=info["state"], status=info["status"], detail=info["detail"])
        rows.append(row)
    summary = {}
    for r in rows:
        summary[r["result"]] = summary.get(r["result"], 0) + 1
    return {"action": "PROBED", "summary": summary, "endpoints": rows}
