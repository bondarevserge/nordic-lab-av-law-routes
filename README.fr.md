[English](README.md) · **Français**

> **Avertissement.** Logiciel libre indépendant de vérification juridique. Il n'est ni affilié à l'Observatoire européen de l'audiovisuel, au Conseil de l'Europe ni à aucune institution, aucun organe ou organisme de l'Union européenne, ni mandaté ni approuvé par eux. Ses résultats établissent uniquement la concordance déterministe avec les textes de sources primaires récupérés et leurs horodatages. Ils ne constituent pas un conseil juridique et ne préjugent en rien du caractère complet ou correct de la transposition en droit national d'une directive ou d'un règlement de l'Union européenne : cette appréciation relève de la compétence de la Commission européenne et de la Cour de justice de l'Union européenne (pour la Norvège, en tant qu'État de l'EEE, de l'Autorité de surveillance AELE et de la Cour AELE).

# Nordic-Baltic Law Routes

Version 0.3.0. Python 3.10 à 3.14, bibliothèque standard uniquement.

Nordic-Baltic Law Routes vérifie, au regard des textes primaires officiels, les affirmations relatives au droit de l'audiovisuel, au droit d'auteur et au droit des médias au Danemark, en Finlande, en Norvège, en Suède, en Lettonie, en Lituanie et en Estonie, ainsi qu'aux actes de l'Union européenne dont ils procèdent. Lorsqu'un élément d'entrée susceptible de modifier la réponse fait défaut, l'outil s'abstient en renvoyant `ABSTAIN` ou `REVIEW` au lieu de procéder par conjecture.

Il est conçu pour les personnes tenues d'établir l'état du droit à une date donnée : chercheurs, juristes des autorités de régulation et des producteurs, journalistes, ainsi que les agents qui répondent à des questions juridiques.

Auteur et mainteneur : Sergei Bondarev · Kulturell Fredsstrategi Bondarev Nordic Lab (Helsinki, Finlande · identifiant d'entreprise (Y-tunnus) 3560780-6) · ORCID [0009-0001-6912-7216](https://orcid.org/0009-0001-6912-7216).

Licence : MIT ([LICENSE](LICENSE)).

## Objet des vérifications

| Question | Source de la réponse |
|---|---|
| Ce projet de loi danois a-t-il abouti à une loi, ou est-il devenu caduc ? | Données ouvertes du Folketing (`oda.ft.dk`), état d'avancement de la procédure et numéro de la loi |
| Que dit exactement le § 4 de la loi n° 615 du 11 juin 2024, y compris les Stk. 2-4 ? | ELI XML de `retsinformation.dk` |
| Les lignes directrices du régulateur sont-elles conformes à la loi ? | Page et modèle de `slks.dk`, comparés au texte de la loi |
| Le Lovvedtak 2 (2026-2027) a-t-il reçu la sanction royale ? | Export du dossier du Storting, étape 5 « LOV » |
| Quand l'obligation d'investissement norvégienne prend-elle effet, et quand le premier rapport est-il dû ? | Lovdata : LOV-2025-02-28-2, FOR-2026-11-27-2510, FOR-2026-11-27-2523 |
| La loi finlandaise 1230/2026 est-elle identique en finnois et en suédois ? | Données ouvertes de Finlex (Akoma Ntoso), 34 empreintes bilingues |
| SFS 2026:1903 impose-t-il une obligation aux opérateurs de réseaux câblés ? | Données ouvertes du Riksdag, PDF de la SFS, versions consolidées de la YGL et de la loi sur la radio et la télévision |
| De quelle version de la loi lettone sur les médias de masse électroniques s'agit-il ? | Analyseur des pages de `likumi.lv` |
| Cet export lituanien ou estonien sauvegardé est-il inchangé ? | Contrôle SHA-256 d'un export sauvegardé de l'e-TAR ou du Riigi Teataja |
| Quelles mesures nationales sont liées à la directive (UE) 2019/789, et depuis quand ? | Entrepôt CELLAR de l'Office des publications de l'Union européenne et registres nationaux |
| Ce lien EUR-Lex ou HUDOC renvoie-t-il réellement à un document ? | Réparateur de liens : pages de vérification HTTP 202, coquilles « faux 200 », pages résiduelles d'archives |

## Deux niveaux de sources

**Niveau 1 : sources officielles consultées en direct.** Finlande (données ouvertes de Finlex), Danemark (ODA du Folketing, retsinformation.dk), Norvège (Lovdata, données du Storting), Suède (données ouvertes du Riksdag, Svensk författningssamling), Lettonie (likumi.lv), l'entrepôt CELLAR de l'Office des publications de l'Union européenne et la base de données HUDOC de la Cour européenne des droits de l'homme.

**Niveau 2 : exports officiels sauvegardés.** La Lituanie (e-TAR) et l'Estonie (Riigi Teataja) restreignent l'accès des clients automatisés autres que les navigateurs. L'outil ne cherche pas à contourner ces restrictions. Une personne sauvegarde l'export depuis le portail officiel, et l'outil contrôle les octets sauvegardés au regard d'une valeur SHA-256 de référence fixée à l'avance, puis découpe le texte en articles ou en sections. Un instantané vérifié prouve que le fichier sauvegardé n'a pas été modifié. Il ne prouve pas que ce fichier corresponde à la version consolidée en vigueur.

L'outil n'interroge jamais de bases de données secondaires. Il ne consulte que les hôtes énumérés dans `nb_law_routes/sources.py`, respecte un intervalle d'au moins 1,1 seconde entre deux requêtes adressées au même hôte, lit le fichier `robots.txt` pour le réparateur de liens et la veille des journaux officiels, et ne contourne jamais une page de vérification ni un CAPTCHA.

## Cinq fonctionnalités

1. **Serveur MCP (Model Context Protocol).** `python3 -m nb_law_routes mcp` met à disposition six outils via l'entrée et la sortie standard (JSON-RPC 2.0) : `verify_citation`, `check_country_route`, `trace_implementing_lineage`, `decide_transition`, `heal_legal_link`, `run_benchmark`. La configuration pour Claude Desktop, Claude Code, OpenAI Codex CLI et Cursor figure dans [docs/QUICKSTART_AND_MCP.fr.md](docs/QUICKSTART_AND_MCP.fr.md). Les instructions destinées aux agents figurent dans [SKILL.md](SKILL.md).
2. **Filiation des mesures nationales d'exécution et de leur entrée en vigueur.** `lineage --celex 32019L0789 --as-of 2026-12-18` énumère les mesures nationales que cet outil retrace pour cinq actes de l'Union européenne (directives 2018/1808, 2019/789, 2019/790 et 2019/882, règlement 2024/1083) ainsi que leur stade à cette date. Un pays pour lequel aucune mesure n'est retracée est signalé comme « non retracé ici », mention qui ne préjuge pas de la question de savoir si cet État a agi.
3. **Filtre de droit transitoire et appréciation à une date donnée.** `transition` détermine le régime applicable à une affaire lorsque les dates de la demande, de la décision, de l'événement, de l'entrée en vigueur et du premier rapport se situent de part et d'autre d'une réforme, et s'abstient lorsqu'une date susceptible de modifier la réponse fait défaut.
4. **Réparateur de liens.** `heal-links` détecte les pages HUDOC qui répondent HTTP 200 avec une coquille applicative quel que soit le document demandé, les pages de vérification anti-robots HTTP 202 d'EUR-Lex, les pages d'erreur résiduelles des archives du web et les captures « PDF » dépourvues de signature PDF, ainsi que les anciennes adresses Finlex et SFS. Il propose l'adresse officielle pérenne et, avec `--live`, contrôle le contenu.
5. **Veille des journaux officiels.** `radar` surveille une liste courte et fixe de registres officiels, ne signale que les changements de stade intervenus depuis l'exécution précédente (`PRIOR_RUN_STATE.json`), s'arrête au bout de 300 secondes et ne signale un stade qu'accompagné d'une citation littérale d'au moins 20 caractères relevée dans le contenu récupéré et haché.

## Démarrage rapide

```bash
python3 -m nb_law_routes demo
python3 -m nb_law_routes benchmark --format markdown
python3 -m nb_law_routes lineage --celex 32019L0789 --as-of 2026-12-18
python3 -m nb_law_routes transition fi-511-2025-permit-fee --application-date 2025-11-03 --decision-date 2026-02-01
python3 -m nb_law_routes cite "Directive (EU) 2019/790, SFS 2026:1903, LOV-2025-02-28-2"
python3 -m nb_law_routes check dk          # en direct
python3 -m nb_law_routes probe             # en direct : état de chaque point d'accès officiel
```

`python3 -m avlaw_routes ...` exécute les mêmes commandes sous l'ancien nom du paquet.

Autres exemples : [docs/QUICKSTART_AND_MCP.fr.md](docs/QUICKSTART_AND_MCP.fr.md).

## Banc d'essai

*Law-in-Force vs. Legal Fiction: 8 European Statutory Traps That Break Legal AI* (« Droit en vigueur contre fiction juridique : 8 pièges législatifs européens qui mettent en échec l'IA juridique ») exécute 31 cas hors ligne. Dans la présente version, les contrôles réussissent 31 cas sur 31 ; un raccourci scripté (première correspondance, code de statut seul, tarif de l'année de la décision, texte non versionné) en réussit 2 sur 31. Les jeux de données d'essai sont synthétiques et calqués sur la structure des registres officiels, et le raccourci a été écrit pour les besoins du banc d'essai : les chiffres montrent l'effet de chaque piège, non les performances d'un quelconque modèle ou produit. Méthode et cas : [docs/METHODOLOGY_AND_BENCHMARK.fr.md](docs/METHODOLOGY_AND_BENCHMARK.fr.md).

## États de sortie

| État | Signification |
|---|---|
| `VERIFIED`, `PARSED`, `VERIFIED_SNAPSHOT` | Le texte récupéré a satisfait à tous les contrôles mentionnés dans le résultat |
| `WATCH`, `NOT_YET_DUE` | Rien à modifier pour l'instant ; un événement daté est à venir |
| `APPLY_OLD_REGIME`, `APPLY_NEW_REGIME`, `REPORT_DUE` | Une décision datée, accompagnée des dates sur lesquelles elle repose |
| `REVIEW` | Les éléments de preuve ont changé, se contredisent ou ne concordent pas ; une personne doit lire la source |
| `ABSTAIN` | Une date ou un document susceptible de modifier la réponse fait défaut |
| `UNVERIFIED`, `BLOCKED`, `HTTP_ERROR`, `TIMEOUT` | Le contrôle en direct n'a pas abouti ; aucune valeur n'y est substituée |

## État de la présente version

Les 177 tests hors ligne réussissent tous sous Python 3.10, 3.11, 3.12, 3.13 et 3.14, y compris un test qui exécute le serveur MCP via l'entrée et la sortie standard.

La vérification en direct (`python3 -m nb_law_routes probe`, `lineage --live` et les commandes `check` par pays) a été exécutée le 18 décembre 2026 sur l'ensemble des 27 points d'accès officiels : 24 sur 27 ont répondu `HTTP 200` avec validation déterministe des contenus primaires — l'entrepôt CELLAR de l'Office des publications de l'Union européenne (10/10 expressions anglaise et française pour `32018L1808`, `32019L0789`, `32019L0790`, `32019L0882` et `32024R1083`), les données ouvertes de Finlex (expressions Akoma Ntoso `fin@` et `swe@` pour la loi 1230/2026 et 34 empreintes bilingues), Lovdata et les données ouvertes du Storting (article 2-22, FOR-2026-11-27-2510 et -2523, dossier 200243 / Lovvedtak 2 (2026-2027)), l'ODA du Folketing, Retsinformation et SLKS (L 70, L 159, loi 615/2024), le Riksdag et la Svensk författningssamling (PDF SFS 2026:1903, SFS 1991:1469, SFS 2010:696, Prop. 2025/26:59), `likumi.lv` et le registre LIVS de la Saeima (`ta/id/214039`, `1454/Lp14`, `1133/Lm14`), ainsi que le point d'accès de conversion HUDOC de la CEDH. Les deux portails de niveau 2 (`e-tar.lt` et `riigiteataja.ee`) ont renvoyé un code `HTTP 403` attendu face à un client non navigateur (traité par contrôle SHA-256 d'exports officiels sauvegardés, sans contournement), et les pages HTML d'`eur-lex.europa.eu` ont renvoyé un code `HTTP 202` anti-robots attendu (détecté et réacheminé automatiquement vers CELLAR).

## Documentation

- [docs/QUICKSTART_AND_MCP.fr.md](docs/QUICKSTART_AND_MCP.fr.md) : commandes et configuration des clients MCP
- [docs/METHODOLOGY_AND_BENCHMARK.fr.md](docs/METHODOLOGY_AND_BENCHMARK.fr.md) : méthode de vérification et les huit pièges
- [SOURCES.fr.md](SOURCES.fr.md) : sources officielles, niveaux de sources et littérature secondaire de référence
- [ROADMAP.md](ROADMAP.md), [CONTRIBUTING.md](CONTRIBUTING.md), [SKILL.md](SKILL.md)
