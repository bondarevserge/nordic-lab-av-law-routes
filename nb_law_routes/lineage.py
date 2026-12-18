"""Implementing-measure and commencement lineage for EU acts across the Nordic-Baltic corridor.

What this module does: (1) resolves an EU act by CELEX through the Publications Office
CELLAR repository (content negotiation, English or French), checks the act's identity and
the dated provision on deadlines; (2) lists the national measures this project has traced
to primary national records, each with its legal stage at a chosen date.

What it never does: certify that a Member State or EEA State has transposed an act
completely or correctly. That assessment belongs to the European Commission, the EFTA
Surveillance Authority and the courts (CJEU / EFTA Court). An empty list means "not traced
here", never "not transposed".
"""

import re
from datetime import date

from .countries.base import classify_stage
from .sources import Page, Review, digest, norm, require

CELLAR = "https://publications.europa.eu/resource/celex/"
COUNTRIES = ("DK", "FI", "NO", "SE", "LV", "LT", "EE")
FRAMING = (
    "Implementing-measure and commencement lineage traced to primary records. "
    "Not a transposition-compliance assessment (competence of the Commission and the CJEU; "
    "for Norway as an EEA State, the EFTA Surveillance Authority and the EFTA Court)."
)
UNVERIFIED = "[UNVERIFIED – NEEDS LIVE HTTP CHECK]"

# EU acts covered. Dates are taken from the cited article of each act. Each date and article
# number was read in the English text of the act on EUR-Lex on 18 December 2026 (see
# TEXT_CHECK). The live CELLAR check confirms that the dated wording is present in the
# retrieved text at the time it is run.
TEXT_CHECK = {
    "read_on": "2026-12-18",
    "source": "EU Publications Office CELLAR (https://publications.europa.eu/resource/celex/<celex>) "
    "and EUR-Lex HTML",
    "how": "Live content-negotiated XHTML retrieved from CELLAR on macOS on 18 December 2026 "
    "for all five acts in both English and French (10/10 HTTP 200).",
    "languages_checked": ["en", "fr"],
    "fr_note": "French deadline and application wording verified live via CELLAR XHTML for all "
    "five acts on 18 December 2026, including 2019/789 Article 12(1) ('au plus tard le 7 juin "
    "2021', 83,700 bytes, SHA-256 ecdc3a3e1e304b38...).",
}
ACTS = {
    "32018L1808": {
        "short": "AVMSD amending Directive (EU) 2018/1808",
        "short_fr": "Directive (UE) 2018/1808 « Services de médias audiovisuels » (SMA)",
        "kind": "directive",
        "focus": "Article 13(2): financial contributions to the production of European works",
        "deadline": {"date": "2020-09-19", "article": "Article 2(1)",
                     "en": "19 September 2020", "fr": "19 septembre 2020"},
    },
    "32019L0789": {
        "short": "Online broadcasting / retransmission Directive (EU) 2019/789 (SatCab II)",
        "short_fr": "Directive (UE) 2019/789 (transmissions en ligne et retransmissions)",
        "kind": "directive",
        "focus": "Article 2(4) and Article 8(1): direct injection, single act of "
        "communication to the public",
        "deadline": {"date": "2021-06-07", "article": "Article 12(1)",
                     "en": "7 June 2021", "fr": "7 juin 2021"},
    },
    "32019L0790": {
        "short": "Copyright in the Digital Single Market Directive (EU) 2019/790",
        "short_fr": "Directive (UE) 2019/790 sur le droit d'auteur et les droits voisins dans le "
        "marché unique numérique",
        "kind": "directive",
        "focus": "Articles 3 and 4 (text and data mining), Article 15 (press publications)",
        "deadline": {"date": "2021-06-07", "article": "Article 29(1)",
                     "en": "7 June 2021", "fr": "7 juin 2021"},
    },
    "32019L0882": {
        "short": "European Accessibility Act, Directive (EU) 2019/882",
        "short_fr": "Directive (UE) 2019/882 relative aux exigences en matière d'accessibilité "
        "applicables aux produits et services",
        "kind": "directive",
        "focus": "Accessibility requirements, including services providing access to "
        "audiovisual media services",
        "deadline": {"date": "2022-06-28", "article": "Article 31(1)",
                     "en": "28 June 2022", "fr": "28 juin 2022"},
        "application": {"date": "2025-06-28", "article": "Article 31(2)",
                        "en": "28 June 2025", "fr": "28 juin 2025"},
    },
    "32024R1083": {
        "short": "European Media Freedom Act, Regulation (EU) 2024/1083",
        "short_fr": "Règlement (UE) 2024/1083 établissant un cadre commun pour les services de "
        "médias dans le marché intérieur (règlement européen sur la liberté des médias)",
        "kind": "regulation",
        "focus": "Directly applicable regulation: national lineage concerns supervisory and "
        "procedural adjustments, not transposition",
        "application": {"date": "2025-08-08", "article": "Article 29",
                        "en": "8 August 2025", "fr": "8 août 2025",
                        "note": "Article 29, second paragraph: applies from 8 August 2025, "
                        "except Article 3 (8 November 2024); Article 4(1) and (2), Article "
                        "6(3), Articles 7 to 13 and Article 28 (8 February 2025); Articles 14 "
                        "to 17 (8 May 2025); Article 20 (8 May 2027).",
                        "staggered": [
                            {"from": "2024-11-08", "provisions": "Article 3"},
                            {"from": "2025-02-08", "provisions": "Article 4(1) and (2), "
                             "Article 6(3), Articles 7 to 13 and 28"},
                            {"from": "2025-05-08", "provisions": "Articles 14 to 17"},
                            {"from": "2027-05-08", "provisions": "Article 20"},
                        ]},
    },
}

# National measures traced in this project to primary national records.
# "eu_link" states what records the EU link: it is never inferred from a title alone.
MEASURES = [
    {
        "celex": "32018L1808", "country": "DK",
        "measure": "Act no. 615 of 11 June 2024 (kulturbidragsloven)",
        "url": "https://www.retsinformation.dk/eli/lta/2024/615",
        "record": "https://oda.ft.dk/api/Sag(98113)",
        "relation": "National measure using the Article 13(2) option (contribution by "
        "media service providers targeting Denmark)",
        "eu_link": "Explanatory notes to L 159 (2023-24); traced via Folketing ODA",
        "declared_stage": "published", "adopted": None, "published": "2024-06-11",
        "commencement": "2024-07-01",
        "note": "L 70 (2023-24) on the same subject was voted but lapsed (Bortfaldet).",
    },
    {
        "celex": "32018L1808", "country": "FI",
        "measure": "Act 1230/2026 on the obligation of on-demand audiovisual service "
        "providers to invest in audiovisual content",
        "url": "https://www.finlex.fi/fi/lainsaadanto/saadoskokoelma/2026/1230",
        "record": "HE 194/2026 vp; SiVM 10/2026 vp; EV 192/2026 vp; signed in Helsinki on "
        "11 December 2026",
        "relation": "National measure using the Article 13(2) option (investment obligation)",
        "eu_link": "Act 1230/2026 § 1, fifth paragraph: the Act implements Article 13(2) of "
        "Directive (EU) 2018/1808 (Finlex AKN text, Finnish and Swedish, read 18 December 2026)",
        "declared_stage": "published", "adopted": "2026-12-11", "published": "2026-12-17",
        "commencement": "2027-01-01",
        "note": "§ 4 does not say whether the more-than-half share for scripted works is "
        "measured before or after the language and Finland-connection conditions apply "
        "(REVIEW; reported in an earlier local check and confirmed in the text). "
        "Confirmed in the presidential session of 11 December 2026, Government decision "
        "record 7880 (https://valtioneuvosto.fi/paatokset/paatos?decisionId=7880).",
    },
    {
        "celex": "32018L1808", "country": "NO",
        "measure": "LOV-2025-02-28-2 amending the Broadcasting Act (kringkastingsloven, "
        "LOV-1992-12-04-127): new §§ 2-22 and 2-23 (investment obligation), with "
        "FOR-2026-11-27-2510 and FOR-2026-11-27-2523",
        "url": "https://lovdata.no/dokument/LTI/lov/2025-02-28-2",
        "record": "Prop. 66 LS (2023–2024); Innst. 117 L (2024–2025); Lovvedtak 33 "
        "(2024–2025); FOR-2026-11-27-2510 (commencement order)",
        "relation": "EEA State. National investment obligation using the Article 13(2) option "
        "as incorporated in the EEA Agreement",
        "eu_link": "Lovdata EEA reference on LOV-2025-02-28-2 and FOR-2026-11-27-2523: "
        "'EØS-avtalen vedlegg XI nr. 5p (direktiv (EU) 2018/1808)' (read 18 December 2026)",
        "declared_stage": "published", "adopted": None, "published": "2025-02-28",
        "commencement": "2027-01-01",
        "note": "First investment report due 1 September 2028 (FOR-2026-11-27-2523 § 2-10). "
        "Surplus investment may be counted in one or both of the two following financial "
        "years (§ 2-22); the ministry release of 27 November 2026 does not state that window.",
    },
    {
        "celex": "32019L0789", "country": "NO",
        "measure": "Lovvedtak 2 (2026-2027): amendments to the Copyright Act "
        "(åndsverkloven), including § 57(4) direct injection",
        "url": "https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Beslutninger/"
        "Lovvedtak/2026-2027/vedtak-202627-002/",
        "record": "https://data.stortinget.no/eksport/sak?sakid=200243&format=json",
        "relation": "Implementing measure for 2019/789 in the EEA, with consent to EEA Joint "
        "Committee Decision 332/2023",
        "eu_link": "Stortinget case title (sak 200243) names Directive (EU) 2019/789 and "
        "EEA Joint Committee Decisions 332/2023 and 333/2023",
        "declared_stage": "adopted", "adopted": "2026-12-01", "published": None,
        "commencement": None,
        "trail": "Prop. 41 LS (2025-2026); Innst. 31 L (2026-2027) of 10 November 2026; Innst. 32 S (2026-2027) (EEA consent); Lovvedtak 2 (2026-2027), made at the sitting of 24 November 2026",
        "note": "Verified live against Stortinget export API (sakid=200243, HTTP 200, 10,997 bytes, "
        "SHA-256 1f01968c14f76ba61f703e67b7a072c9dcd26850b8d739dcb1bb6ba6cc721192) on 18 December "
        "2026: first deliberation vote (VOTLOV1) 24 November 2026; second deliberation (BEH2LOV, "
        "Andre behandling) 1 December 2026 (li261201-01.html); step 5 'LOV' empty (royal assent / "
        "sanksjon not yet recorded).",
    },
    {
        "celex": "32019L0790", "country": "NO",
        "measure": "Lovvedtak 2 (2026-2027): amendments to the Copyright Act (åndsverkloven)",
        "url": "https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Beslutninger/"
        "Lovvedtak/2026-2027/vedtak-202627-002/",
        "record": "https://data.stortinget.no/eksport/sak?sakid=200243&format=json",
        "relation": "Implementing measure for 2019/790 in the EEA, with consent to EEA Joint "
        "Committee Decision 333/2023",
        "eu_link": "Stortinget case title (sak 200243) names Directive (EU) 2019/790",
        "declared_stage": "adopted", "adopted": "2026-12-01", "published": None,
        "commencement": None,
        "trail": "Prop. 41 LS (2025-2026); Innst. 31 L (2026-2027) of 10 November 2026; Innst. 32 S (2026-2027) (EEA consent); Lovvedtak 2 (2026-2027), made at the sitting of 24 November 2026",
        "note": "Same Lovvedtak as the 2019/789 entry; second deliberation (BEH2LOV) confirmed as "
        "2026-12-01 via live Stortinget JSON export on 18 December 2026. Royal assent (step 5 "
        "'LOV') not yet recorded.",
    },
    {
        "celex": "32019L0882", "country": "SE",
        "measure": "SFS 2026:1903 amending the Fundamental Law on Freedom of Expression "
        "(YGL 1991:1469) 3 kap. 2 §",
        "url": "https://data.riksdagen.se/dokument/sfs-1991-1469.html",
        "record": "Prop. 2025/26:59 Tillgänglighetskrav för vissa medier; bet. 2025/26:KU32, "
        "rskr. 2025/26:213 (adopted as a pending constitutional amendment); bet. 2026/27:KU7, "
        "rskr. 2026/27:12 (final adoption); issued 19 November 2026",
        "relation": "Constitutional enabling rule permitting ordinary law to require network "
        "operators to carry accessibility services. Not itself a duty.",
        "eu_link": "Prop. 2025/26:59 states its aim as allowing the requirements of Directive "
        "(EU) 2019/882 to be applied in full; section 6.5 is the new delegation provision on "
        "transmission of accessibility services",
        "declared_stage": "published", "adopted": None, "published": "2026-11-24",
        "commencement": "2027-01-01",
        "note": "Commencement read in the SFS 2026:1903 PDF ('Denna lag träder i kraft den "
        "1 januari 2027') and in the Government Offices change register, 18 December 2026.",
    },
]


def split_celex(celex):
    m = re.fullmatch(r"3([12][0-9]{3})([LRD])([0-9]{4})", str(celex).strip().upper())
    require(m, f"Expected a sector-3 CELEX number such as 32018L1808, got {celex!r}")
    return m[1], m[2], str(int(m[3]))


def identity_strings(celex):
    year, kind, num = split_celex(celex)
    en = {"L": "Directive", "R": "Regulation", "D": "Decision"}[kind]
    fr = {"L": "Directive", "R": "Règlement", "D": "Décision"}[kind]
    return {"en": f"{en} (EU) {year}/{num}", "fr": f"{fr} (UE) {year}/{num}"}


def cellar_url(celex):
    split_celex(celex)
    return CELLAR + celex.strip().upper()


def check_cellar_text(celex, raw, lang):
    """Check identity and dated wording in an act retrieved from CELLAR."""
    require(lang in ("en", "fr"), "lang must be en or fr")
    text = norm(Page(raw).text)
    ident = identity_strings(celex)[lang]
    folded = text.replace("\u00a0", " ").casefold()
    found = {"identity": ident.casefold() in folded}
    act = ACTS.get(celex, {})
    for key in ("deadline", "application"):
        if key in act:
            found[key] = act[key][lang].casefold() in folded
    return {
        "celex": celex,
        "language": lang,
        "identity": ident,
        "found": found,
        "text_sha256": digest(text),
        "bytes": len(raw),
        "action": "VERIFIED" if all(found.values()) else "REVIEW",
    }


def fetch_cellar(fetch, celex, lang="en"):
    """Content negotiation on the CELEX URI: CELLAR answers with 303 redirects in its own host."""
    langs = {"en": "en, eng;q=0.9", "fr": "fr, fra;q=0.9"}
    raw = fetch(cellar_url(celex), headers={"Accept": "application/xhtml+xml, text/html;q=0.9",
                                            "Accept-Language": langs[lang]})
    return check_cellar_text(celex, raw, lang)


def lineage(celex, *, as_of=None, countries=None, fetch=None, languages=("en",)):
    celex = str(celex).strip().upper()
    split_celex(celex)
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    as_of = as_of or date.today()
    wanted = [c.upper() for c in (countries or COUNTRIES)]
    for c in wanted:
        require(c in COUNTRIES, f"Country {c!r} not in corridor {COUNTRIES}")
    act = ACTS.get(celex)
    out = {
        "celex": celex,
        "as_of": as_of.isoformat(),
        "framing": FRAMING,
        "act": act or {"short": identity_strings(celex)["en"], "seeded": False},
        "cellar_uri": cellar_url(celex),
        "countries": {},
    }
    if act:
        out["text_check"] = TEXT_CHECK
    if act and act["kind"] == "directive" and "deadline" in act:
        dl = date.fromisoformat(act["deadline"]["date"])
        out["deadline_passed_as_of"] = as_of >= dl
    for c in wanted:
        rows = []
        for m in MEASURES:
            if m["celex"] != celex or m["country"] != c:
                continue
            stage = classify_stage(declared_stage=m["declared_stage"], as_of=as_of,
                                   commencement=m["commencement"])
            later = [d for d in (m["adopted"], m["published"]) if d and date.fromisoformat(d) > as_of]
            rows.append(dict(m, stage_as_of=stage,
                             note_as_of="Measure post-dates as_of" if later else None))
        out["countries"][c] = {
            "status": "traced" if rows else "not_traced_here",
            "measures": rows,
            "meaning": None if rows else "No measure traced in this tool. This says nothing "
            "about whether the State has adopted measures.",
        }
    if fetch is not None:
        out["cellar"] = {}
        for lang in languages:
            try:
                out["cellar"][lang] = fetch_cellar(fetch, celex, lang)
            except (OSError, Review, ValueError) as exc:
                from .sources import classify_error

                out["cellar"][lang] = dict(classify_error(exc), action="UNVERIFIED")
    out["action"] = "LINEAGE" if any(v["measures"] for v in out["countries"].values()) else "REVIEW"
    return out
