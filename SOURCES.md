**English** · [Français](SOURCES.fr.md)

> **Disclaimer.** Independent open-source legal-verification software. It is not affiliated with, commissioned by or endorsed by the European Audiovisual Observatory, the Council of Europe or any institution, body, office or agency of the European Union. Its outputs show only whether retrieved primary-source texts and their timestamps match deterministic checks. They are not legal advice, and they carry no implication as to whether any EU directive or regulation has been completely or correctly transposed into national law: that assessment belongs to the European Commission and the Court of Justice of the European Union (for Norway as an EEA State, the EFTA Surveillance Authority and the EFTA Court).

# Sources

The tool reads only the official hosts listed in `nb_law_routes/sources.py`. Redirects are followed only within the same host and over HTTPS. Requests to one host are spaced at least 1.1 seconds apart. The tool identifies itself as `nb-law-routes/0.3 public research (+stdlib urllib)`.

## Tier 1: live official sources

| Country | Host | Record | Used for |
|---|---|---|---|
| Denmark | `oda.ft.dk` | Folketing Open Data, `Sag(96448)` (L 70) and `Sag(98113)` (L 159) | Bill status and law number |
| Denmark | `www.retsinformation.dk` | `eli/lta/2024/615/xml` | Act 615 of 11 June 2024, §§ 4, 5, 9 and 13 |
| Denmark | `slks.dk` | Agency for Culture and Palaces guidance on the cultural contribution | Comparison with § 4(4) of the Act |
| Norway | `lovdata.no` | LOV-2025-02-28-2, FOR-2026-11-27-2510, FOR-2026-11-27-2523 | Investment obligation, commencement, first reporting date |
| Norway | `data.stortinget.no`, `www.stortinget.no` | Case 200243; Lovvedtak 2 (2026-2027) | Step 5 "LOV" (royal assent); § 57(4) wording |
| Finland | `opendata.finlex.fi`, `www.finlex.fi` | Akoma Ntoso expressions `fin@` and `swe@`, Act 1230/2026; 34 fingerprinted provisions | Bilingual identity and stage |
| Sweden | `data.riksdagen.se`, `www.riksdagen.se` | SFS document list for 2026:1903; consolidated SFS 1991:1469 and SFS 2010:696; Prop. 2025/26:59 | Constitutional enabling provision versus statutory duty |
| Sweden | `www.svenskforfattningssamling.se` | `SFS2026-1903.pdf` | Published text of SFS 2026:1903 |
| Latvia | `likumi.lv`, `www.saeima.lv`, `titania.saeima.lv` | Electronic Mass Media Law (`ta/id/214039`); Saeima records | Consolidated text; urgency status |
| EU | `publications.europa.eu` | CELLAR `resource/celex/{CELEX}`, English and French | Act identity and text |
| EU | `eur-lex.europa.eu` | `legal-content/.../TXT/HTML/?uri=CELEX:...` | Detected and rerouted to CELLAR when it answers HTTP 202 |
| ECtHR | `hudoc.echr.coe.int` | Conversion endpoint `app/conversion/docx/html/body` | Full text of a judgment or decision |

Other allowlisted hosts used by the URL builders and the radar: `www.vestnesis.lv`, `www.neplp.lv`, `mediemyndigheten.se`, `svenskforfattningssamling.se`.

## Tier 2: saved official exports

| Country | Host | How it is used |
|---|---|---|
| Lithuania | `www.e-tar.lt`, `e-seimas.lrs.lt`, `www.rtk.lt`, `www.lkc.lt` | A person saves the export from the official portal; the tool checks the SHA-256 of the saved bytes and splits the text into articles |
| Estonia | `www.riigiteataja.ee`, `www.riigikogu.ee`, `ttja.ee`, `adr.rik.ee` | The same, with sections (§) |

These portals restrict automated clients that are not browsers. The tool does not try to get past those restrictions. `python3 -m nb_law_routes probe` still records what each portal returns to a plain request.

## Status of live endpoints in this release

Verified live via `python3 -m nb_law_routes probe` on 18 December 2026: 24 of 27 official endpoints returned live `HTTP 200` (all Tier-1 national portals, EU CELLAR in English and French, and ECtHR HUDOC conversion); the 2 Tier-2 portals (`www.e-tar.lt` and `www.riigiteataja.ee`) returned expected `HTTP 403` to plain `urllib` requests and are verified via SHA-256 checks on saved official exports; and `eur-lex.europa.eu` HTML returned `HTTP 202` (detected and rerouted to EU CELLAR).

## Secondary literature

Secondary literature is read for context. It is never queried by the tool and never used as evidence for a result.

- European Audiovisual Observatory (Council of Europe, Strasbourg). Its legal publications, including IRIS Legal Observations and the IRIS Plus and IRIS Special reports, provide comparative accounts of national audiovisual law across Europe, including investment obligations for audiovisual media services and the transposition of the Audiovisual Media Services Directive. They are a valuable starting point for research; for the purposes of this tool, the national primary texts and the CELLAR texts listed above are the record checked.
- The EU acts traced in the lineage table are cited by CELEX number and read in CELLAR: Directive (EU) 2018/1808 (32018L1808), Directive (EU) 2019/789 (32019L0789), Directive (EU) 2019/790 (32019L0790), Directive (EU) 2019/882 (32019L0882) and Regulation (EU) 2024/1083 (32024R1083).
