**English** · [Français](METHODOLOGY_AND_BENCHMARK.fr.md)

> **Disclaimer.** Independent open-source legal-verification software. It is not affiliated with, commissioned by or endorsed by the European Audiovisual Observatory, the Council of Europe or any institution, body, office or agency of the European Union. Its outputs show only whether retrieved primary-source texts and their timestamps match deterministic checks. They are not legal advice, and they carry no implication as to whether any EU directive or regulation has been completely or correctly transposed into national law: that assessment belongs to the European Commission and the Court of Justice of the European Union (for Norway as an EEA State, the EFTA Surveillance Authority and the EFTA Court).

# Methodology and benchmark

## What the tool claims, and what it does not

The tool answers one kind of question: does the official text, as retrieved on a stated date, say what a claim says it says, and was it at the claimed stage on the claimed date? Every answer names the document, the address, the date of retrieval and, where the body was read, its SHA-256 hash.

It does not interpret the law, assess whether a State has met its obligations under EU or EEA law, or replace reading the source. Where the evidence does not settle a question, it returns `REVIEW` or `ABSTAIN` rather than an answer.

## Principles

1. **Primary sources only.** Parliamentary records, official gazettes, consolidated legislation published by the State, the EU Publications Office and the European Court of Human Rights. No secondary databases are queried. Secondary literature is cited in [SOURCES.md](../SOURCES.md) as reading, not as evidence for a result.
2. **Stages are kept apart.** A bill that is tabled, adopted by parliament, given royal assent or promulgated, published, in force, or repealed is at a different stage, and each stage needs its own evidence. "Adopted" is not "law", and "published" is not "in force".
3. **Money stages are kept apart.** Announced, allocated, contracted, disbursed and paid are different facts. An allocation list does not show that money was paid.
4. **Point in time.** Each answer is given for a date (`--as-of`). A transitional provision can keep an earlier rule or tariff for matters pending before commencement; the transition gate applies it only when the dates it depends on are known.
5. **Deterministic abstention.** If a date or document that would change the answer is missing, the answer is `ABSTAIN` and the missing input is named.
6. **No fallback.** A failed live request is reported with the status received. A stored value is never shown as if it had just been retrieved.
7. **Respect for the source.** Only allowlisted official hosts, at least 1.1 seconds between requests to the same host, `robots.txt` read for crawling functions, and no attempt to get past a challenge page, CAPTCHA or firewall. Sources that refuse automated clients are handled as Tier 2 snapshots that a person saves.

## How each country is checked

| Country | Records | What is checked |
|---|---|---|
| Denmark | Folketing ODA cases 96448 (L 70) and 98113 (L 159); retsinformation.dk ELI XML for Act 615 of 11 June 2024; SLKS guidance | L 70 lapsed (no law number) even after a positive vote; L 159 became Act 615; §§ 4, 5, 9 and 13 parsed, including Stk. 2-4 placed after the closing `</Paragraf>` by amending markup; guidance compared with § 4(4) |
| Norway | Lovdata LOV-2025-02-28-2, FOR-2026-11-27-2510, FOR-2026-11-27-2523; Stortinget case 200243 | Commencement and first reporting date; whether step 5 "LOV" (royal assent) is recorded for Lovvedtak 2 (2026-2027); § 57(4) direct-injection wording |
| Finland | Finlex open data (Akoma Ntoso), Act 1230/2026 and 34 bilingual fingerprints | Finnish and Swedish texts match clause by clause; published is not in force before 1 January 2027; legislative references HE 194/2026 vp, SiVM 10/2026 vp and EV 192/2026 vp |
| Sweden | Riksdagen open data; SFS 2026:1903 PDF; consolidated SFS 1991:1469 (YGL) and SFS 2010:696 | SFS 2026:1903 is recorded in the consolidated YGL ("t.o.m. SFS 2026:1903"); YGL chapter 3 § 2 enables an obligation, and the Radio and Television Act chapter 9 §§ 1-2 carries the duty, capped at four public-service programme services |
| Latvia | likumi.lv, Saeima records | Page parser for the Electronic Mass Media Law; urgency revocation; annex rows modified versus added |
| Lithuania, Estonia | Saved e-TAR and Riigi Teataja exports | SHA-256 of the saved bytes; articles or sections split; allocation diff (replacement, not addition); TTJA gate |
| EU | CELLAR (`publications.europa.eu/resource/celex/...`), English and French expressions | The returned text contains the act's own identity string; HTTP 202 pages are not documents |
| ECtHR | HUDOC conversion endpoint | The item has full text; a page that returns the same application shell for any item is not evidence |

## Benchmark v2

*Law-in-Force vs. Legal Fiction: 8 European Statutory Traps That Break Legal AI.*

Each trap is a set of cases. For each case the benchmark runs two strategies on the same input and scores both against the expected answer; nothing is scored by hand.

- **System:** the checks in this package.
- **Naive:** a short scripted shortcut of the kind a retrieval pipeline often takes: the first match, HTTP 200 means valid, "adopted" means in force, the decision-year tariff applies, text without a version is current.

The naive column shows what each trap does to that shortcut. It is not a measurement of any model or product. The fixtures are synthetic, modelled on the structure of the official records and labelled as fixtures; the scores say nothing about whether live sources are available.

Run it with `python3 -m nb_law_routes benchmark --format markdown`.

| Trap | What breaks | System | Naive |
|---|---|---|---|
| 1 | Denmark: subsections (Stk.) added by an amending act sit after the closing `</Paragraf>` tag, so a parser that stops at the tag loses them | 3/3 | 1/3 |
| 2 | Finland: two printed wordings of one provision, and a fee tariff that depends on when the matter became pending, not on the decision year | 4/4 | 0/4 |
| 3 | Finland: Finnish and Swedish texts number subsections differently, and wrapper changes in the XML look like text changes | 5/5 | 1/5 |
| 4 | Denmark: L 70 received a positive vote and still lapsed; L 159 became Act 615 of 11 June 2024 | 2/2 | 0/2 |
| 5 | Adopted, assented, published, in force and first report due are five different dates | 6/6 | 0/6 |
| 6 | Denmark: regulator guidance ("eller hvis") departs from Act 615 § 4(4) | 2/2 | 0/2 |
| 7 | Lithuania and Latvia: a revised allocation replaces the earlier one and is not added to it; an annex row can be modified rather than added; allocated is not disbursed | 3/3 | 0/3 |
| 8 | A HUDOC page that returns HTTP 200 for any item, an EUR-Lex HTTP 202 challenge, an archive error stub and a "PDF" without a PDF signature | 6/6 | 0/6 |
| | **Total** | **31/31** | **2/31** |

### Reading the results

The system passes all 31 cases because the cases were written for the failure modes the checks were built to catch. That shows the checks do what they say on these inputs. It does not show that they catch failures nobody has written a case for, and it does not show that live sources will return what the fixtures model. Some naive answers are fixed values by construction (for example the decision-year tariff), so the naive score should be read case by case rather than as a rate.

## Known limits

- Live checks depend on the official hosts being reachable and unchanged. A change in a site's markup or API produces `REVIEW` or a parse failure, never a silent pass.
- The Latvian page parser and the Swedish consolidated-text anchors were written from the documented page structure and need to be checked against current pages.
- Tier 2 snapshots prove that a saved file has not changed. They do not prove that the saved file is the current consolidated text.
- The lineage table covers the measures traced in `nb_law_routes/lineage.py` only. "Not traced here" means exactly that.
- EU transposition and application dates in the lineage table are taken from the acts' final provisions and should be checked against the CELLAR text with `lineage --live`.
