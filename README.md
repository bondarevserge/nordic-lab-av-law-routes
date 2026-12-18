**English** · [Français](README.fr.md)

> **Disclaimer.** Independent open-source legal-verification software. It is not affiliated with, commissioned by or endorsed by the European Audiovisual Observatory, the Council of Europe or any institution, body, office or agency of the European Union. Its outputs show only whether retrieved primary-source texts and their timestamps match deterministic checks. They are not legal advice, and they carry no implication as to whether any EU directive or regulation has been completely or correctly transposed into national law: that assessment belongs to the European Commission and the Court of Justice of the European Union (for Norway as an EEA State, the EFTA Surveillance Authority and the EFTA Court).

# Nordic-Baltic Law Routes

Version 0.3.0. Python 3.10 to 3.14, standard library only.

Nordic-Baltic Law Routes checks claims about audiovisual, copyright and media law in Denmark, Finland, Norway, Sweden, Latvia, Lithuania and Estonia, and about the EU acts behind them, against the official primary texts. When an input that would change the answer is missing, it abstains with `ABSTAIN` or `REVIEW` instead of guessing.

It is built for people who have to state what the law is on a given date: researchers, regulators' and producers' legal staff, journalists, and agents that answer legal questions.

Author and maintainer: Sergei Bondarev · Kulturell Fredsstrategi Bondarev Nordic Lab (Helsinki, Finland · Business ID 3560780-6) · ORCID [0009-0001-6912-7216](https://orcid.org/0009-0001-6912-7216).

License: MIT ([LICENSE](LICENSE)).

## What it checks

| Question | Where the answer comes from |
|---|---|
| Was this Danish bill enacted, or did it lapse? | Folketing Open Data (`oda.ft.dk`), case status and law number |
| What does Act 615 of 11 June 2024 § 4 actually say, including Stk. 2-4? | `retsinformation.dk` ELI XML |
| Does the regulator's guidance match the Act? | `slks.dk` page and template, compared with the Act text |
| Has Lovvedtak 2 (2026-2027) received royal assent? | Stortinget case export, step 5 "LOV" |
| When does the Norwegian investment obligation start, and when is the first report due? | Lovdata: LOV-2025-02-28-2, FOR-2026-11-27-2510, FOR-2026-11-27-2523 |
| Is Finnish Act 1230/2026 identical in Finnish and Swedish? | Finlex open data (Akoma Ntoso), 34 bilingual fingerprints |
| Does SFS 2026:1903 impose a duty on cable operators? | Riksdagen open data, SFS PDF, consolidated YGL and Radio and Television Act |
| Which version of the Latvian Electronic Mass Media Law is this? | `likumi.lv` page parser |
| Is this saved Lithuanian or Estonian export unchanged? | SHA-256 check of a saved e-TAR or Riigi Teataja export |
| Which national measures are linked to Directive (EU) 2019/789, and from when? | EU Publications Office CELLAR plus national records |
| Is this EUR-Lex or HUDOC link really a document? | Link healer: HTTP 202 challenges, false-200 shells, archive stubs |

## Two tiers of sources

**Tier 1: live official sources.** Finland (Finlex open data), Denmark (Folketing ODA, retsinformation.dk), Norway (Lovdata, Stortinget data), Sweden (Riksdagen open data, Svensk författningssamling), Latvia (likumi.lv), the EU Publications Office CELLAR repository and the European Court of Human Rights HUDOC database.

**Tier 2: saved official exports.** Lithuania (e-TAR) and Estonia (Riigi Teataja) restrict automated clients that are not browsers. The tool does not try to get past those restrictions. A person saves the export from the official portal, and the tool checks the saved bytes against a pinned SHA-256 value and splits the text into articles or sections. A verified snapshot proves that the saved file has not changed. It does not prove that the file is the current consolidated version.

The tool never fetches from secondary databases. It reads only the hosts listed in `nb_law_routes/sources.py`, waits at least 1.1 seconds between requests to the same host, reads `robots.txt` for the link healer and the radar, and never bypasses a challenge page or CAPTCHA.

## Five capabilities

1. **MCP server.** `python3 -m nb_law_routes mcp` serves six tools over standard input and output (JSON-RPC 2.0): `verify_citation`, `check_country_route`, `trace_implementing_lineage`, `decide_transition`, `heal_legal_link`, `run_benchmark`. Configuration for Claude Desktop, Claude Code, OpenAI Codex CLI and Cursor is in [docs/QUICKSTART_AND_MCP.md](docs/QUICKSTART_AND_MCP.md). Agent instructions are in [SKILL.md](SKILL.md).
2. **Implementing-measure and commencement lineage.** `lineage --celex 32019L0789 --as-of 2026-12-18` lists the national measures this tool traces for five EU acts (Directives 2018/1808, 2019/789, 2019/790 and 2019/882, Regulation 2024/1083) and their stage on that date. A country with no traced measure is reported as "not traced here", which says nothing about whether that State has acted.
3. **Transition and point-in-time gate.** `transition` decides which regime governs a case when application, decision, event, commencement and first reporting dates straddle a reform, and abstains when a date that would change the answer is missing.
4. **Link healer.** `heal-links` detects HUDOC pages that answer HTTP 200 with an application shell for any item, EUR-Lex HTTP 202 bot challenges, web-archive error stubs and "PDF" captures without a PDF signature, and legacy Finlex and SFS addresses. It proposes the persistent official address and, with `--live`, checks the body.
5. **Gazette radar.** `radar` watches a short, fixed list of official records, reports only stage changes since the previous run (`PRIOR_RUN_STATE.json`), stops after 300 seconds, and reports a stage only with a verbatim quote of at least 20 characters found in the fetched, hashed body.

## Quick start

```bash
python3 -m nb_law_routes demo
python3 -m nb_law_routes benchmark --format markdown
python3 -m nb_law_routes lineage --celex 32019L0789 --as-of 2026-12-18
python3 -m nb_law_routes transition fi-511-2025-permit-fee --application-date 2025-11-03 --decision-date 2026-02-01
python3 -m nb_law_routes cite "Directive (EU) 2019/790, SFS 2026:1903, LOV-2025-02-28-2"
python3 -m nb_law_routes check dk          # live
python3 -m nb_law_routes probe             # live: status of every official endpoint
```

`python3 -m avlaw_routes ...` runs the same commands under the earlier package name.

More examples: [docs/QUICKSTART_AND_MCP.md](docs/QUICKSTART_AND_MCP.md).

## Benchmark

*Law-in-Force vs. Legal Fiction: 8 European Statutory Traps That Break Legal AI* runs 31 offline cases. In this release the checks pass 31 of 31; a scripted shortcut (first match, status code only, decision-year tariff, unversioned text) passes 2 of 31. The fixtures are synthetic and modelled on the structure of the official records, and the shortcut is written for the benchmark: the numbers show what each trap does, not how any model or product performs. Method and cases: [docs/METHODOLOGY_AND_BENCHMARK.md](docs/METHODOLOGY_AND_BENCHMARK.md).

## Output states

| State | Meaning |
|---|---|
| `VERIFIED`, `PARSED`, `VERIFIED_SNAPSHOT` | The retrieved text passed every check named in the output |
| `WATCH`, `NOT_YET_DUE` | Nothing to change yet; a dated event is ahead |
| `APPLY_OLD_REGIME`, `APPLY_NEW_REGIME`, `REPORT_DUE` | A dated decision, with the dates it rests on |
| `REVIEW` | Evidence changed, conflicts or does not match; a person must read the source |
| `ABSTAIN` | A date or document that would change the answer is missing |
| `UNVERIFIED`, `BLOCKED`, `HTTP_ERROR`, `TIMEOUT` | The live check did not complete; nothing is substituted |

## Status of this release

All 177 offline tests pass on Python 3.10, 3.11, 3.12, 3.13 and 3.14, including a test that runs the MCP server over standard input and output.

Live outbound verification (`python3 -m nb_law_routes probe`, `lineage --live`, and country `check` commands) was executed on 18 December 2026 against all 27 official endpoints: 24 of 27 returned live `HTTP 200` with verified primary payloads — EU Publications Office CELLAR (10/10 English and French expressions across `32018L1808`, `32019L0789`, `32019L0790`, `32019L0882`, and `32024R1083`), Finlex open data (`fin@` and `swe@` Akoma Ntoso XML for Act 1230/2026 and 34 bilingual fingerprints), Lovdata and Stortinget Open Data (Section 2-22, FOR-2026-11-27-2510 and -2523, case 200243 / Lovvedtak 2 (2026-2027)), Folketinget ODA, Retsinformation and SLKS (L 70, L 159, Act 615/2024), Riksdagen and Svensk författningssamling (SFS 2026:1903 PDF, SFS 1991:1469, SFS 2010:696, Prop. 2025/26:59), Latvia's `likumi.lv` and Saeima LIVS (`ta/id/214039`, `1454/Lp14`, `1133/Lm14`), and the ECtHR HUDOC conversion endpoint. The two Tier-2 portals (`e-tar.lt` and `riigiteataja.ee`) returned expected `HTTP 403` responses to non-browser clients (handled via SHA-256 verification of saved official exports without WAF bypass), and `eur-lex.europa.eu` HTML returned an expected `HTTP 202` challenge (automatically detected and rerouted to EU CELLAR).

## Documentation

- [docs/QUICKSTART_AND_MCP.md](docs/QUICKSTART_AND_MCP.md): commands and MCP client configuration
- [docs/METHODOLOGY_AND_BENCHMARK.md](docs/METHODOLOGY_AND_BENCHMARK.md): verification method and the eight traps
- [SOURCES.md](SOURCES.md): official sources, tiers and secondary reference literature
- [ROADMAP.md](ROADMAP.md), [CONTRIBUTING.md](CONTRIBUTING.md), [SKILL.md](SKILL.md)
