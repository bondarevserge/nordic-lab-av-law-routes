[English](SOURCES.md) · **Français**

> **Avertissement.** Logiciel libre indépendant de vérification juridique. Il n'est ni affilié à l'Observatoire européen de l'audiovisuel, au Conseil de l'Europe ni à aucune institution, aucun organe ou organisme de l'Union européenne, ni mandaté ni approuvé par eux. Ses résultats établissent uniquement la concordance déterministe avec les textes de sources primaires récupérés et leurs horodatages. Ils ne constituent pas un conseil juridique et ne préjugent en rien du caractère complet ou correct de la transposition en droit national d'une directive ou d'un règlement de l'Union européenne : cette appréciation relève de la compétence de la Commission européenne et de la Cour de justice de l'Union européenne (pour la Norvège, en tant qu'État de l'EEE, de l'Autorité de surveillance AELE et de la Cour AELE).

# Sources

L'outil ne consulte que les hôtes officiels énumérés dans `nb_law_routes/sources.py`. Les redirections ne sont suivies qu'au sein d'un même hôte et en HTTPS. Les requêtes adressées à un même hôte sont espacées d'au moins 1,1 seconde. L'outil s'identifie comme `nb-law-routes/0.3 public research (+stdlib urllib)`.

## Niveau 1 : sources officielles consultées en direct

| Pays | Hôte | Registre | Utilisation |
|---|---|---|---|
| Danemark | `oda.ft.dk` | Données ouvertes du Folketing, `Sag(96448)` (L 70) et `Sag(98113)` (L 159) | État d'avancement du projet de loi et numéro de la loi |
| Danemark | `www.retsinformation.dk` | `eli/lta/2024/615/xml` | Loi n° 615 du 11 juin 2024, §§ 4, 5, 9 et 13 |
| Danemark | `slks.dk` | Lignes directrices de l'Agence de la culture et des palais relatives à la contribution culturelle | Comparaison avec le § 4(4) de la loi |
| Norvège | `lovdata.no` | LOV-2025-02-28-2, FOR-2026-11-27-2510, FOR-2026-11-27-2523 | Obligation d'investissement, entrée en vigueur, date du premier rapport |
| Norvège | `data.stortinget.no`, `www.stortinget.no` | Affaire 200243 ; Lovvedtak 2 (2026-2027) | Étape 5 « LOV » (sanction royale) ; libellé du § 57(4) |
| Finlande | `opendata.finlex.fi`, `www.finlex.fi` | Expressions Akoma Ntoso `fin@` et `swe@`, loi 1230/2026 ; 34 dispositions dotées d'une empreinte | Identité bilingue et stade |
| Suède | `data.riksdagen.se`, `www.riksdagen.se` | Liste des documents SFS pour 2026:1903 ; versions consolidées de SFS 1991:1469 et SFS 2010:696 ; Prop. 2025/26:59 | Habilitation constitutionnelle par opposition à l'obligation légale |
| Suède | `www.svenskforfattningssamling.se` | `SFS2026-1903.pdf` | Texte publié de SFS 2026:1903 |
| Lettonie | `likumi.lv`, `www.saeima.lv`, `titania.saeima.lv` | Loi sur les médias de masse électroniques (`ta/id/214039`) ; registres de la Saeima | Texte consolidé ; statut de la procédure d'urgence |
| UE | `publications.europa.eu` | CELLAR `resource/celex/{CELEX}`, en anglais et en français | Identité et texte de l'acte |
| UE | `eur-lex.europa.eu` | `legal-content/.../TXT/HTML/?uri=CELEX:...` | Détecté et réacheminé vers CELLAR lorsqu'il répond HTTP 202 |
| Cour européenne des droits de l'homme (CEDH) | `hudoc.echr.coe.int` | Point d'accès de conversion `app/conversion/docx/html/body` | Texte intégral d'un arrêt ou d'une décision |

Autres hôtes figurant sur la liste d'hôtes autorisés et utilisés par les générateurs d'URL et la veille des journaux officiels : `www.vestnesis.lv`, `www.neplp.lv`, `mediemyndigheten.se`, `svenskforfattningssamling.se`.

## Niveau 2 : exports officiels sauvegardés

| Pays | Hôte | Mode d'utilisation |
|---|---|---|
| Lituanie | `www.e-tar.lt`, `e-seimas.lrs.lt`, `www.rtk.lt`, `www.lkc.lt` | Une personne sauvegarde l'export depuis le portail officiel ; l'outil contrôle l'empreinte SHA-256 des octets sauvegardés et découpe le texte en articles |
| Estonie | `www.riigiteataja.ee`, `www.riigikogu.ee`, `ttja.ee`, `adr.rik.ee` | Même procédé, avec découpage en sections (§) |

Ces portails restreignent l'accès des clients automatisés autres que les navigateurs. L'outil ne cherche pas à contourner ces restrictions. `python3 -m nb_law_routes probe` enregistre néanmoins ce que chaque portail renvoie à une requête simple.

## État des points d'accès en direct dans la présente version

Vérifiés en direct via `python3 -m nb_law_routes probe` le 18 décembre 2026 : 24 points d'accès officiels sur 27 ont répondu `HTTP 200` (l'ensemble des portails nationaux de niveau 1, l'entrepôt CELLAR de l'UE en anglais et en français, et le point d'accès de conversion HUDOC de la CEDH) ; les 2 portails de niveau 2 (`www.e-tar.lt` et `www.riigiteataja.ee`) ont renvoyé un code `HTTP 403` attendu face à `urllib` et sont vérifiés par contrôle SHA-256 d'exports officiels sauvegardés ; enfin, les pages HTML d'`eur-lex.europa.eu` ont renvoyé `HTTP 202` (détecté et réacheminé vers CELLAR).

## Littérature secondaire

La littérature secondaire est lue à titre de contexte. Elle n'est jamais interrogée par l'outil ni utilisée comme élément de preuve à l'appui d'un résultat.

- Observatoire européen de l'audiovisuel (Conseil de l'Europe, Strasbourg). Ses publications juridiques, notamment IRIS – Observations juridiques et les rapports IRIS Plus et IRIS Spécial, offrent des présentations comparatives du droit national de l'audiovisuel en Europe, y compris des obligations d'investissement applicables aux services de médias audiovisuels et de la transposition de la directive « Services de médias audiovisuels ». Elles constituent un point de départ précieux pour la recherche ; aux fins du présent outil, ce sont les textes primaires nationaux et les textes CELLAR énumérés ci-dessus qui constituent le registre contrôlé.
- Les actes de l'Union européenne retracés dans le tableau de filiation sont cités par leur numéro CELEX et lus dans CELLAR : directive (UE) 2018/1808 (32018L1808), directive (UE) 2019/789 (32019L0789), directive (UE) 2019/790 (32019L0790), directive (UE) 2019/882 (32019L0882) et règlement (UE) 2024/1083 (32024R1083).
