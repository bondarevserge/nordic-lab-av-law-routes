# Source checks and limits

The examples were reviewed on 16 December 2026. Each live command records the requested URLs, retrieval times and response digests. Hashes help locate a changed source. An editor still needs to check applicability and subsequent amendments.

## Finland

```sh
python3 -m avlaw_routes fi verify --show-text
python3 -m avlaw_routes fi versions 710/2011
python3 -m avlaw_routes fi read 710/2011 11 --version 20230244
python3 -m avlaw_routes fi read 971/2025 7 --original --language swe
```

The first command reopens the cited clauses in Finnish and Swedish. It returns matched source wording with working English notes. `same_clause_new_response` means the full download changed while the normalized clause still matched. A changed clause, wrong identity or unavailable source requires review. The offline example remains a dated illustration.

The last two commands distinguish a particular consolidated expression from an instrument as published. Copy a version token exactly from the list. Use `--version base` for an empty suffix. A modification timestamp or a consolidation date cannot establish when a particular amendment took effect. If the same section occurs twice, both wordings are returned for review.

### What controls the screening example

| Decision | Source | What to check |
|---|---|---|
| Permit | [710/2011 §11](https://www.finlex.fi/fi/lainsaadanto/2011/710#chp_3__sec_11) | An application for one event or a period. Grant is discretionary. Check any venue, timing or age conditions. |
| Authority | [511/2025 §7(1), (8), (11)](https://www.finlex.fi/fi/lainsaadanto/2025/511#sec_7) | On 1 January 2026 the Finnish Arts and Culture Agency, Kuvi, took over pending matters. Other statutory references to KAVI now point to Kuvi. |
| Applicable fee rules | [971/2025 §7(1)–(2)](https://www.finlex.fi/fi/lainsaadanto/2025/971#sec_7) and [1152/2023 §7](https://www.finlex.fi/fi/lainsaadanto/2023/1152#sec_7) | Check when this same matter legally became pending. |
| Standard permit fee | [1152/2023 §1(1) point 2](https://www.finlex.fi/fi/lainsaadanto/2023/1152#sec_1) and [971/2025 §1(1) point 2](https://www.finlex.fi/fi/lainsaadanto/2025/971#sec_1) | €165 or €170 per permit. Classification has a separate per-programme price. |
| Payment | [1152/2023 §3](https://www.finlex.fi/fi/lainsaadanto/2023/1152#sec_3) and [971/2025 §3](https://www.finlex.fi/fi/lainsaadanto/2025/971#sec_3) | A refusal still attracts the fee. A full waiver is discretionary for specified public educational or cultural work and qualifying public-benefit cultural activities. Confirm the grant. |

For a written application, get the competent authority’s receipt or case record for the initiating document under [434/2003 §20](https://www.finlex.fi/fi/lainsaadanto/2003/434#part_2__chp_4__sec_20). For an electronic filing, check when the message was available for processing. [13/2003 §10](https://www.finlex.fi/fi/lainsaadanto/2003/13#chp_3__sec_10) contains a narrow fallback when a system failure or comparable problem prevents establishing arrival and the sending time is reliably established.

## Denmark and Norway

A Danish bill number needs its parliamentary session. Compare [L 70](https://oda.ft.dk/api/Sag(96448)?$expand=Periode,Sagsstatus) and [L 159](https://oda.ft.dk/api/Sag(98113)?$expand=Periode,Sagsstatus). A voted text can survive after a bill lapses. The Danish check compares these stages with [Act 615](https://www.retsinformation.dk/eli/lta/2024/615), agency material and selected OPUS cells. A shared title is a clue. Confirm the connection in the [explanatory notes, p. 9](https://www.retsinformation.dk/eli/ft/202312L00159/pdf#page=9).

```sh
python3 -m avlaw_routes find --session 20231 --bill L70
python3 -m avlaw_routes check no --as-of 2026-12-16
```

For a Norwegian investment story, compare the [amending act](https://lovdata.no/dokument/LTI/lov/2025-02-28-2), [commencement order](https://lovdata.no/dokument/LTI/forskrift/2026-11-27-2510) and [reporting order](https://lovdata.no/dokument/LTI/forskrift/2026-11-27-2523). The reviewed start for §§2-22 and 2-23 is 1 January 2027. The first investment report under the reviewed §2-10 has a separate due date of 1 September 2028. At or after commencement the command asks for a fresh check.

## Add a local case

Copy the [Finnish example](avlaw_routes/examples/fi-screening.json) outside the package. Replace the facts, sources, output conditions, review date and scope. Use public references and keep case records separate.

- Define each input as a date or one of a list of allowed values. Set a prompt that describes the evidence needed.
- Give each output its own dependencies, citations and scope limit. Each rule must cover exactly those dependencies. Date intervals include both endpoints. An enumeration uses the same value at both ends.
- Include a locator, an English note and at least one HTTPS source under each citation. Keep a counterexample and a missing-input test.
- Run `python3 -m avlaw_routes review path/to/case.json --fact decision=2026-02-02`. This reads local JSON only. It rejects overlapping rules and unknown facts. The live verification command is restricted to the bundled Finnish example.

A successful local evaluation may contain `null` and a request for confirmation. Exit code 2 signals an invalid request, incomplete extraction or a failed source check. A completed Danish `REVIEW` flags a substantive discrepancy. It is the expected case result.

## Network, attribution and scope

The demo, local evaluation and tests run offline. Live commands send public references or title terms to the specified sources. The Danish check submits fixed public search parameters to OPUS. Avoid entering confidential titles or unpublished case details. The optional `python3 -m avlaw_routes.compare_formats` check uses a separately installed Poppler `pdftotext` executable.

- [Finlex open data](https://www.finlex.fi/fi/avoin-data) is provided by Finland’s Ministry of Justice and maintained by the Legal Register Centre. [Finlex terms](https://www.finlex.fi/fi/ukk) identify [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for its open data. Live output normalizes whitespace and can extract parts of a document. English notes are independent interpretations.
- [Folketinget](https://oda.ft.dk/), [Retsinformation](https://www.retsinformation.dk/), [Slots- og Kulturstyrelsen](https://slks.dk/omraader/medier-og-tech/kulturbidraget/) and [Lovdata](https://lovdata.no/) provide the other national materials. Consult their respective terms before redistributing a download.
- The European Audiovisual Observatory’s [IRIS Merlin](https://merlin.obs.coe.int/) and [OPUS](https://opus.obs.coe.int/disclaimer) supply references and comparisons. OPUS describes twice-yearly updates and recommends checking national bulletins.

The package contains code, synthetic tests, explanatory examples, reference identifiers and fingerprints. No source documents, workbooks, databases, third-party packages or private research files are included. The checks do not certify a filing or resolve every subsequent amendment.
