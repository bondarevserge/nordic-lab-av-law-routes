# Roadmap

> Independent open-source legal-verification software. Not affiliated with, commissioned by or endorsed by the European Audiovisual Observatory, the Council of Europe or any EU institution. Not legal advice; no implication as to whether any EU act has been completely or correctly transposed.

## Completed in v0.3.0 (18 December 2026)

- Executed live `probe`, `lineage --live`, and country `check` commands across all 27 official endpoints (24/27 live `HTTP 200`, 2 Tier-2 `HTTP 403` portals handled via SHA-256 export verification, 1 `HTTP 202` HTML challenge rerouted to EU CELLAR).
- Verified English and French expressions for all five traced EU acts (`32018L1808`, `32019L0789`, `32019L0790`, `32019L0882`, `32024R1083`) directly via EU Publications Office CELLAR.
- Verified `likumi.lv/ta/id/214039` consolidated passport parsing (102 articles + 54 transitional rules), Swedish Riksdagen HTML consolidated amendments (`SFS 1991:1469`, `SFS 2010:696`) and `SFS 2026:1903` PDF, Finnish bilingual Akoma Ntoso XML (`1230/2026` + 34 fingerprints), Danish Folketing ODA / Retsinformation (`L 70`, `L 159`, `Act 615/2024`), and Norwegian Lovdata / Stortinget XML (`sak 200243`, confirming first reading `19.11.2026` and second reading `01.12.2026`).
- Released under the MIT License (`LICENSE`).

## Ongoing Statutory Watch & Next Milestones

- Record royal assent (step 5 `LOV`), enacted statute number, and commencement date for Norwegian `Lovvedtak 2 (2026-2027)` once published on Stortinget and Lovdata.
- Record the third-reading plenary vote and proclamation of Latvian Saeima bill `1454/Lp14` once published on Saeima LIVS and `vestnesis.lv`.
- Expand traced national implementing measures for the five EU acts, each with primary record URL and stage.
- Add Tier 2 snapshot readers for additional official export formats from `e-TAR` and `Riigi Teataja`.
- Expand the statutory-trap benchmark with cases drawn from published legislative corrigenda and judicial decisions.
