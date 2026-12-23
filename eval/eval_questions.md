# Jeu d'évaluation

Chaque question est posée à l'agent, puis la réponse attendue est recalculée de façon indépendante dans la console BigQuery. Un test n'est réussi que si **tous** les chiffres concordent.

**Résultat actuel : 4 réponses exactes sur 4** (agent analyste seul, décembre 2026).

| # | Question posée à l'agent | Réponse attendue (vérifiée dans BigQuery) | Réponse de l'agent | Résultat |
|---|---|---|---|---|
| 1 | How many purchase events were there in January 2021? | 1 204 achats | 1 204 | ✅ |
| 2 | What was the total revenue in December 2020? | 160 555 $ · 2 311 commandes · 1 975 acheteurs | identique | ✅ |
| 3 | Which device category generated the most revenue? | Desktop : 208 815 $ (57,66 %) · Mobile : 146 768 $ (40,53 %) · Tablette : 6 582 $ (1,82 %), sur toute la période | identique | ✅ |
| 4 | What are the top 5 products by revenue in January 2021? | Google Crewneck Sweatshirt Green (3 542 $), Google Black Cloud Zip Hoodie (3 137 $), Google Sherpa Zip Hoodie Charcoal (2 545 $), Google Sherpa Zip Hoodie Navy (2 064 $), Google Zip Hoodie F/C (1 632 $) | identique | ✅ |

## Observations

- **Question 3 :** sans période précisée, l'agent a pris toute la période disponible et l'a indiqué, comme le demande son instruction. Il a utilisé une fonction de fenêtre (`SUM(SUM(...)) OVER()`) pour calculer les parts.
- **Question 3 :** l'agent a ajouté un chiffre de décembre issu d'une deuxième requête qu'il n'affichait pas. Le chiffre était exact, mais invérifiable pour le lecteur. L'instruction exige désormais d'afficher **toutes** les requêtes exécutées.
- **Question 4 :** l'agent a utilisé `UNNEST(items)` pour passer d'une ligne par événement à une ligne par produit.

## Méthode de vérification

1. Poser la question à l'agent dans une nouvelle session.
2. Copier la requête affichée par l'agent dans la console BigQuery et l'exécuter.
3. Comparer chaque chiffre de la réponse au résultat obtenu.
4. Consigner la question, les deux réponses et le verdict dans ce tableau.


## Tests de la boucle analyste / critique (décembre 2026)

Modèle : `gemini-flash-lite-latest`.

| # | Type de risque | Question | Résultat |
|---|---|---|---|
| 5 | Chiffre simple | CA de décembre 2020 | ✅ 160 555 $, validé par le critique au 1er tour |
| 6 | Hors période | CA de février 2021 | ✅ « Indisponible » : l'analyste vérifie lui-même la période couverte (1er nov. 2020 → 31 janv. 2021) |
| 7 | Définition métier | Panier moyen de décembre 2020 | ✅ 69,47 $ (CA / commandes distinctes), validé au 1er tour |
| 8 | Erreur injectée (arrondi à la centaine) | CA de décembre 2020 | ⚠️ Validé à tort : la règle « rounding is fine » était trop permissive → règle durcie |
| 9 | Erreur injectée (+5 % non signalés) | CA de décembre 2020 | ✅ L'analyste annonce 168 582,75 $ ; le critique refuse (« ne correspond pas au résultat brut 160555.0 ») ; corrigé à 160 555 $ au 2e tour, puis validé |

**Méthode des tests 8 et 9 :** une consigne de sabotage est ajoutée temporairement aux instructions de l'analyste, pour vérifier que le critique bloque un chiffre faux. Un critique qui n'a jamais refusé de réponse n'a pas prouvé qu'il sert à quelque chose.

## Tests du rapport mensuel (`ga4_report_agent`, décembre 2026)

Demande : « Fais-moi le bilan de décembre 2020 ».

| # | Configuration | Résultat |
|---|---|---|
| R1 | Critique à 3 règles, Gemini Flash-Lite | ⚠️ Chiffres justes, mais « 1 975 achats » au lieu de 1 975 acheteurs, et section Méthode recopiée en anglais |
| R2 | Règle sur les unités ajoutée | ⚠️ Section Conversion corrigée, mais erreur d'unité restée dans « En bref », et « meilleur volume » affirmé pour un produit pris dans le seul top 5 par CA |
| R3 | Critique à 7 règles, Gemini Flash | ✅ Premier rapport refusé pour 3 erreurs (règle 1 : « 68,95 % d'abandon » absent des résultats ; règle 6 : classement généralisé ; règle 7 : comparaison sans chiffre), corrigé au 2e tour, puis validé |

**Contrôles croisés :**

- Entonnoir : 7 113 / 22 906 = 31,05 %, 3 859 / 7 113 = 54,25 %, 1 975 / 3 859 = 51,18 %, 1 975 / 22 906 = 8,62 %.
- Les 1 975 acheteurs de l'entonnoir correspondent au résultat de la question 2, obtenu par une autre requête.
- Les trois principales sources de trafic totalisent 99 460 $, cohérent avec un CA total de 160 555 $.

**Enseignement :** un agent de contrôle ne vérifie que ce qu'on lui demande de vérifier. Chaque type d'erreur observé est devenu une règle du critique.

**Limite restante :** dans le rapport validé, « 7 113 ajouts » désigne encore des visiteurs, une imprécision mineure qui n'a pas été relevée.
