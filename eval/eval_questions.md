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
