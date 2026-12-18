---
name: nb-law-routes
description: Check claims about Nordic and Baltic audiovisual, copyright and media law, and the EU acts behind them, against official primary sources with the nb-law-routes MCP tools. Use when a question turns on whether a bill became law, what a provision says on a date, when a rule or report applies, which national measure relates to an EU act, or whether a legal link is a real document.
---

# Nordic-Baltic Law Routes

These tools check primary sources. They are not legal advice and say nothing about whether an EU act has been completely or correctly transposed; that is for the European Commission and the Court of Justice of the European Union (for Norway, the EFTA Surveillance Authority and the EFTA Court).

## When to use which tool

| Question | Tool |
|---|---|
| Is this citation or link a real, current official document? | `verify_citation` (set `live` to fetch) or `heal_legal_link` |
| Did the Danish bill pass, what does the Norwegian or Swedish record show, is the Finnish text identical in both languages? | `check_country_route` with `dk`, `no`, `se` or `fi-1230` and `live: true` |
| Which national measures relate to an EU act, and at what stage on a date? | `trace_implementing_lineage` |
| Which regime applies to a case, or is a report due? | `decide_transition` with the dates you have |
| How does the tool behave on known traps? | `run_benchmark` |

## How to report results

- Quote the state the tool returns (`VERIFIED`, `REVIEW`, `ABSTAIN`, `BLOCKED` ...) and the document, address and retrieval date it names.
- `ABSTAIN` means a date or document that would change the answer is missing. Ask for it or say it is missing; do not fill it in.
- `REVIEW` means a person must read the source. Do not turn it into an answer.
- `BLOCKED`, `HTTP_ERROR`, `TIMEOUT` and `UNVERIFIED` mean the live check did not complete. Say so; do not answer from memory instead.
- Keep stages apart: adopted is not in force, published is not in force, allocated is not paid.
- "Not traced here" in the lineage output means this tool holds no measure for that country. It does not mean the country has adopted none.
