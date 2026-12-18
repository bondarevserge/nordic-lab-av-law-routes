[English](METHODOLOGY_AND_BENCHMARK.md) · **Français**

> **Avertissement.** Logiciel libre indépendant de vérification juridique. Il n'est ni affilié à l'Observatoire européen de l'audiovisuel, au Conseil de l'Europe ni à aucune institution, aucun organe ou organisme de l'Union européenne, ni mandaté ni approuvé par eux. Ses résultats établissent uniquement la concordance déterministe avec les textes de sources primaires récupérés et leurs horodatages. Ils ne constituent pas un conseil juridique et ne préjugent en rien du caractère complet ou correct de la transposition en droit national d'une directive ou d'un règlement de l'Union européenne : cette appréciation relève de la compétence de la Commission européenne et de la Cour de justice de l'Union européenne (pour la Norvège, en tant qu'État de l'EEE, de l'Autorité de surveillance AELE et de la Cour AELE).

# Méthodologie et banc d'essai

## Ce que l'outil affirme, et ce qu'il n'affirme pas

L'outil répond à un seul type de question : le texte officiel, tel que récupéré à une date déterminée, dit-il ce qu'une affirmation lui prête, et se trouvait-il au stade allégué à la date alléguée ? Chaque réponse indique le document, l'adresse, la date de récupération et, lorsque le contenu a été lu, son empreinte SHA-256.

L'outil n'interprète pas le droit, n'apprécie pas si un État a respecté les obligations qui lui incombent en vertu du droit de l'Union ou du droit de l'EEE, et ne dispense pas de la lecture de la source. Lorsque les éléments de preuve ne permettent pas de trancher une question, il renvoie `REVIEW` ou `ABSTAIN` plutôt qu'une réponse.

## Principes

1. **Sources primaires exclusivement.** Documents parlementaires, journaux officiels, législation consolidée publiée par l'État, Office des publications de l'Union européenne et Cour européenne des droits de l'homme. Aucune base de données secondaire n'est interrogée. La littérature secondaire est citée dans [SOURCES.fr.md](../SOURCES.fr.md) à titre de lecture, et non comme élément de preuve à l'appui d'un résultat.
2. **Distinction des stades.** Un projet de loi déposé, un texte adopté par le Parlement, revêtu de la sanction royale ou promulgué, publié au Journal officiel ou au recueil des lois, entré en vigueur ou abrogé se trouve chaque fois à un stade différent, et chaque stade exige sa propre pièce justificative. « Adopté » ne signifie pas « loi », et « publié » ne signifie pas « en vigueur ».
3. **Distinction des stades financiers.** Les montants annoncés, alloués, engagés, décaissés et versés constituent des faits distincts. Une liste d'allocations ne démontre pas que les fonds ont été versés.
4. **Appréciation à une date donnée.** Chaque réponse est donnée pour une date (`--as-of`). Une disposition transitoire peut maintenir une règle ou un tarif antérieur pour les demandes pendantes avant l'entrée en vigueur ; le filtre de droit transitoire ne l'applique que lorsque les dates dont elle dépend sont connues.
5. **Abstention déterministe.** Si une date ou un document susceptible de modifier la réponse fait défaut, la réponse est `ABSTAIN` et l'élément manquant est indiqué.
6. **Aucune solution de repli.** Une requête en direct ayant échoué est signalée avec le statut reçu. Une valeur stockée n'est jamais présentée comme si elle venait d'être récupérée.
7. **Respect de la source.** Uniquement les hôtes officiels figurant sur la liste d'hôtes autorisés, un intervalle d'au moins 1,1 seconde entre deux requêtes adressées au même hôte, la lecture de `robots.txt` pour les fonctions d'exploration, et aucune tentative de contourner une page de vérification, un CAPTCHA ou un pare-feu. Les sources qui refusent les clients automatisés sont traitées comme des instantanés de niveau 2 sauvegardés par une personne.

## Modalités de contrôle par pays

| Pays | Registres | Objet du contrôle |
|---|---|---|
| Danemark | Affaires 96448 (L 70) et 98113 (L 159) de l'ODA du Folketing ; ELI XML de retsinformation.dk pour la loi n° 615 du 11 juin 2024 ; lignes directrices de la SLKS | L 70 est devenu caduc (aucun numéro de loi) même après un vote favorable ; L 159 est devenu la loi n° 615 ; §§ 4, 5, 9 et 13 analysés, y compris les Stk. 2-4 placés après la balise fermante `</Paragraf>` par le balisage de l'acte modificatif ; lignes directrices comparées au § 4(4) |
| Norvège | Lovdata LOV-2025-02-28-2, FOR-2026-11-27-2510, FOR-2026-11-27-2523 ; affaire 200243 du Storting | Entrée en vigueur et date du premier rapport ; inscription ou non de l'étape 5 « LOV » (sanction royale) pour le Lovvedtak 2 (2026-2027) ; libellé du § 57(4) relatif à l'injection directe |
| Finlande | Données ouvertes de Finlex (Akoma Ntoso), loi 1230/2026 et 34 empreintes bilingues | Concordance des textes finnois et suédois clause par clause ; un texte publié n'est pas en vigueur avant le 1er janvier 2027 ; références législatives HE 194/2026 vp, SiVM 10/2026 vp et EV 192/2026 vp |
| Suède | Données ouvertes du Riksdag ; PDF de SFS 2026:1903 ; versions consolidées de SFS 1991:1469 (YGL) et SFS 2010:696 | SFS 2026:1903 est mentionnée dans la version consolidée de la YGL (« t.o.m. SFS 2026:1903 ») ; le chapitre 3, § 2, de la YGL (loi fondamentale sur la liberté d'expression) contient une habilitation constitutionnelle, et le chapitre 9, §§ 1-2, de la loi sur la radio et la télévision fixe l'obligation légale, plafonnée à quatre services de programmes de service public |
| Lettonie | likumi.lv, registres de la Saeima | Analyseur de pages pour la loi sur les médias de masse électroniques ; révocation de la procédure d'urgence ; distinction entre lignes d'annexe modifiées et lignes ajoutées |
| Lituanie, Estonie | Exports sauvegardés de l'e-TAR et du Riigi Teataja | SHA-256 des octets sauvegardés ; découpage en articles ou en sections ; comparaison des allocations (remplacement, et non ajout) ; filtre TTJA |
| UE | CELLAR (`publications.europa.eu/resource/celex/...`), expressions anglaise et française | Le texte renvoyé contient la chaîne d'identification propre à l'acte ; les pages HTTP 202 ne sont pas des documents |
| Cour européenne des droits de l'homme (CEDH) | Point d'accès de conversion de HUDOC | Le document comporte le texte intégral ; une page qui renvoie la même coquille applicative quel que soit le document ne constitue pas un élément de preuve |

## Banc d'essai v2

*Law-in-Force vs. Legal Fiction: 8 European Statutory Traps That Break Legal AI* (« Droit en vigueur contre fiction juridique : 8 pièges législatifs européens qui mettent en échec l'IA juridique »).

Chaque piège correspond à un ensemble de cas. Pour chaque cas, le banc d'essai applique deux stratégies à la même entrée et les note toutes deux au regard de la réponse attendue ; aucune notation n'est effectuée manuellement.

- **Système :** les contrôles du présent paquet.
- **Naïf :** un court raccourci scripté, du type de ceux qu'emprunte souvent une chaîne de recherche documentaire : la première correspondance, HTTP 200 signifie valide, « adopté » signifie en vigueur, le tarif de l'année de la décision s'applique, un texte sans version est le texte en vigueur.

La colonne « Naïf » montre l'effet de chaque piège sur ce raccourci. Elle ne constitue pas une mesure des performances d'un quelconque modèle ou produit. Les jeux de données d'essai sont synthétiques, calqués sur la structure des registres officiels et signalés comme tels ; les scores ne disent rien de la disponibilité des sources en direct.

Pour l'exécuter : `python3 -m nb_law_routes benchmark --format markdown`.

| Piège | Point de rupture | Système | Naïf |
|---|---|---|---|
| 1 | Danemark : les alinéas (Stk.) ajoutés par un acte modificatif se trouvent après la balise fermante `</Paragraf>`, de sorte qu'un analyseur qui s'arrête à cette balise les perd | 3/3 | 1/3 |
| 2 | Finlande : deux libellés imprimés d'une même disposition, et un tarif de redevance qui dépend de la date à laquelle la demande est devenue pendante, et non de l'année de la décision | 4/4 | 0/4 |
| 3 | Finlande : les textes finnois et suédois numérotent différemment les alinéas, et des modifications de l'enveloppe XML ressemblent à des modifications du texte | 5/5 | 1/5 |
| 4 | Danemark : L 70 a fait l'objet d'un vote favorable et est néanmoins devenu caduc ; L 159 est devenu la loi n° 615 du 11 juin 2024 | 2/2 | 0/2 |
| 5 | L'adoption, la sanction royale, la publication, l'entrée en vigueur et l'échéance du premier rapport correspondent à cinq dates différentes | 6/6 | 0/6 |
| 6 | Danemark : les lignes directrices du régulateur (« eller hvis ») s'écartent du § 4(4) de la loi n° 615 | 2/2 | 0/2 |
| 7 | Lituanie et Lettonie : une allocation révisée remplace l'allocation antérieure et ne s'y ajoute pas ; une ligne d'annexe peut être modifiée plutôt qu'ajoutée ; alloué ne signifie pas décaissé | 3/3 | 0/3 |
| 8 | Une page HUDOC qui renvoie HTTP 200 quel que soit le document, une page de vérification HTTP 202 d'EUR-Lex, une page d'erreur résiduelle d'archive et un « PDF » dépourvu de signature PDF | 6/6 | 0/6 |
| | **Total** | **31/31** | **2/31** |

### Lecture des résultats

Le système réussit les 31 cas parce que ceux-ci ont été rédigés en fonction des modes de défaillance que les contrôles ont été conçus pour détecter. Cela montre que les contrôles font ce qu'ils annoncent sur ces entrées. Cela ne montre pas qu'ils détectent des défaillances pour lesquelles personne n'a rédigé de cas, ni que les sources en direct renverront ce que modélisent les jeux de données d'essai. Certaines réponses naïves sont des valeurs fixes par construction (par exemple le tarif de l'année de la décision), de sorte que le score naïf doit être lu cas par cas plutôt que comme un taux.

## Limites connues

- Les contrôles en direct supposent que les hôtes officiels soient accessibles et inchangés. Une modification du balisage ou de l'API d'un site produit `REVIEW` ou un échec de l'analyse, jamais une réussite silencieuse.
- L'analyseur de pages letton et les ancres des textes consolidés suédois ont été rédigés à partir de la structure de page documentée et doivent être vérifiés au regard des pages actuelles.
- Les instantanés de niveau 2 prouvent qu'un fichier sauvegardé n'a pas été modifié. Ils ne prouvent pas que le fichier sauvegardé soit le texte consolidé en vigueur.
- Le tableau de filiation ne couvre que les mesures retracées dans `nb_law_routes/lineage.py`. « Non retracé ici » signifie exactement cela.
- Les dates de transposition et d'application des actes de l'Union figurant dans le tableau de filiation sont tirées des dispositions finales de ces actes et doivent être vérifiées au regard du texte CELLAR au moyen de `lineage --live`.
