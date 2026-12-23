# GA4 Analyst Agent

**Un agent IA d'analyse marketing qui répond en langage naturel à des questions business sur les données Google Analytics 4, en écrivant et en exécutant ses propres requêtes SQL sur BigQuery.**

Les chiffres ne viennent jamais du modèle : l'agent écrit la requête, un outil Python sécurisé l'exécute sur BigQuery, puis un second agent vérifie que chaque chiffre de la réponse provient bien des résultats réels.

Le projet contient deux applications :

- **`ga4_agent`** répond à une question ponctuelle (« Quel est le panier moyen de décembre 2020 ? ») avec une boucle analyste / critique.
- **`ga4_report_agent`** produit un bilan marketing mensuel : trois analystes travaillent en parallèle, un rédacteur sans accès aux données assemble le rapport, et un critique le vérifie chiffre par chiffre.

`Python` · `Google ADK` · `Gemini` · `BigQuery` · `SQL` · `Google Cloud`

---

## Sommaire

- [Exemple](#exemple)
- [Architecture](#architecture)
- [Rapport mensuel multi-agents](#rapport-mensuel-multi-agents)
- [Un outil SQL sécurisé](#un-outil-sql-sécurisé)
- [Évaluation](#évaluation)
- [Données](#données)
- [Structure du projet](#structure-du-projet)
- [Installation](#installation)
- [Limites connues](#limites-connues)
- [Prochaines étapes](#prochaines-étapes)
- [Compétences mises en œuvre](#compétences-mises-en-œuvre)

---

## Exemple

**Question :** *What are the top 5 products by revenue in January 2021?*

**Réponse de l'agent :**

> In January 2021, the top-selling product by revenue was the Google Crewneck Sweatshirt Green, followed by four other hoodie and sweatshirt apparel items.
>
> 1. Google Crewneck Sweatshirt Green : 3 542 $ (78 unités)
> 2. Google Black Cloud Zip Hoodie : 3 137 $ (55 unités)
> 3. Google Sherpa Zip Hoodie Charcoal : 2 545 $ (46 unités)
> 4. Google Sherpa Zip Hoodie Navy : 2 064 $ (36 unités)
> 5. Google Zip Hoodie F/C : 1 632 $ (33 unités)

**Requête écrite et exécutée par l'agent :**

```sql
SELECT
  item.item_name,
  ROUND(SUM(item.item_revenue_in_usd), 2) AS total_revenue,
  SUM(item.quantity) AS total_quantity
FROM
  `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`,
  UNNEST(items) AS item
WHERE
  _TABLE_SUFFIX BETWEEN '20210101' AND '20210131'
  AND event_name = 'purchase'
GROUP BY
  item.item_name
ORDER BY
  total_revenue DESC
LIMIT 5;
```

Le résultat a été recalculé de façon indépendante dans la console BigQuery : les cinq produits, leurs revenus et leurs quantités sont identiques.

---

## Architecture

![Architecture de GA4 Analyst Agent](docs/images/architecture.png)

Le système est construit avec **Google Agent Development Kit (ADK)**. Un `LoopAgent` fait travailler deux agents Gemini à tour de rôle, trois fois au maximum :

| Agent | Rôle | Outil |
|---|---|---|
| `sql_analyst` | Comprend la question, écrit et exécute les requêtes, rédige l'analyse avec toutes les requêtes utilisées | `run_sql` |
| `critic` | Compare chaque chiffre de l'analyse aux résultats bruts des requêtes, puis valide ou renvoie des corrections | `exit_loop` |

Les deux agents communiquent par l'**état de session**, avec des clés `temp:` effacées à la fin de chaque question :

| Clé | Écrite par | Lue par |
|---|---|---|
| `temp:query_log` | `run_sql` (chaque requête réussie et ses lignes) | `critic` |
| `temp:analysis` | `sql_analyst` | `critic` |
| `temp:critic_feedback` | `critic` | `sql_analyst`, au tour suivant |

Le critique n'a **pas** accès à BigQuery : il ne peut que comparer ce qui a réellement été calculé, sans produire de nouveaux chiffres.

**Choix de conception**

- **Instruction structurée** ([`prompts.py`](ga4_agent/prompts.py)) : identité, carte des données GA4, méthode, règles SQL, limites et format de réponse.
- **Température à 0** pour des requêtes et des réponses reproductibles.
- **Nouvelles tentatives automatiques** (`HttpRetryOptions`) en cas d'erreur temporaire du modèle (503).
- **Transparence** : l'agent doit afficher toutes les requêtes exécutées, pour que chaque chiffre soit vérifiable par le lecteur.

---

## Rapport mensuel multi-agents

![Pipeline de rapport mensuel](docs/images/report_pipeline.png)

À la demande « Fais-moi le bilan de décembre 2020 », l'application [`ga4_report_agent`](ga4_report_agent/agent.py) enchaîne deux étapes dans un `SequentialAgent` :

1. **Analyses en parallèle (`ParallelAgent`, schéma fan-out / fan-in).** Trois analystes indépendants interrogent BigQuery en même temps : sources d'acquisition, entonnoir de conversion (vue produit → panier → paiement → achat) et meilleurs produits.
2. **Rédaction et vérification (`LoopAgent`, 3 tours maximum).** Un rédacteur assemble le rapport, puis un critique le compare aux résultats bruts des requêtes. Tant qu'un chiffre ne correspond pas, le rapport repart chez le rédacteur avec la liste des corrections.

| Agent | Rôle | Outil | Modèle |
|---|---|---|---|
| `traffic_analyst` | Visiteurs, commandes et CA par source de trafic | `run_sql` | Gemini Flash-Lite |
| `funnel_analyst` | Visiteurs à chaque étape de l'entonnoir et taux de passage | `run_sql` | Gemini Flash-Lite |
| `product_analyst` | Top 5 des produits par CA, avec les quantités | `run_sql` | Gemini Flash-Lite |
| `report_writer` | Rédige le rapport à partir des trois analyses uniquement | aucun | Gemini Flash-Lite |
| `report_critic` | Vérifie chaque chiffre, la période, les unités et les classements | `exit_loop` | Gemini Flash |

**Choix de conception**

- **Moindre privilège** : le rédacteur n'a aucun outil. Il ne peut que reprendre des chiffres déjà calculés, que le critique peut retrouver dans les journaux de requêtes.
- **Une clé d'état par agent** : agents parallèles et état de session partagé font courir un risque d'écrasement (condition de course). Chaque analyste écrit donc dans sa propre clé (`temp:analysis_traffic`…), et `run_sql` tient un journal par agent (`temp:query_log_<agent>`).
- **Un modèle plus fort pour le contrôle** : les agents qui produisent tournent sur Flash-Lite, le critique sur Flash. Le contrôle est l'étape où une erreur coûte le plus cher, et il ne représente qu'un appel par tour.
- **Des règles issues des erreurs observées** : le critique applique 7 règles ([`prompts.py`](ga4_report_agent/prompts.py)). Les règles sur les unités, les classements et les affirmations sans chiffre ont été ajoutées après des erreurs réellement constatées en test.

**Extrait du rapport validé (décembre 2020) :**

> **Conversion.** 22 906 visiteurs ont consulté des articles, 7 113 les ont ajoutés au panier (31,05 %), 3 859 ont débuté le paiement (54,25 % du panier) et 1 975 ont finalisé l'achat (51,18 % du checkout). Le taux de conversion global de la vue article à l'achat s'établit à 8,62 %.

Les 1 975 acheteurs retrouvés par l'analyste de l'entonnoir correspondent au chiffre de référence de l'évaluation, obtenu par une requête différente.

---

## Un outil SQL sécurisé

![Les trois contrôles de run_sql](docs/images/safety_checks.png)

L'outil [`run_sql`](ga4_agent/tools.py) applique trois contrôles avant de renvoyer des données à l'agent :

1. **Lecture seule** : la requête doit commencer par `SELECT` ou `WITH`, et aucun mot de modification (`DELETE`, `DROP`, `UPDATE`…) n'est accepté.
2. **Dry run** : BigQuery valide la requête et estime le volume lu, sans l'exécuter. Au-delà de 1 Go, la requête est refusée.
3. **Résultat non vide** : un résultat vide est refusé, pour que l'agent ne puisse pas « analyser » du vide.

Ces contrôles sont complétés par une **défense en profondeur** : `maximum_bytes_billed` fait respecter la limite de volume par BigQuery lui-même, et les résultats sont plafonnés à 100 lignes pour ne pas saturer le contexte du modèle.

Chaque refus renvoie un **message écrit pour l'agent**, avec la correction à apporter (par exemple *« Filter the dates with _TABLE_SUFFIX »*). L'agent peut ainsi corriger sa requête et réessayer seul.

Les contrôles sont testés dans [`test_tools.py`](test_tools.py) sur quatre cas : une requête correcte, une tentative de suppression, une requête invalide et un résultat vide.

---

## Évaluation

Chaque réponse de l'agent est recalculée de façon indépendante dans la console BigQuery. Un test n'est réussi que si tous les chiffres concordent.

**Résultat actuel : 4 réponses exactes sur 4.**

| # | Question | Résultat |
|---|---|---|
| 1 | How many purchase events were there in January 2021? | ✅ 1 204 achats |
| 2 | What was the total revenue in December 2020? | ✅ 160 555 $, 2 311 commandes, 1 975 acheteurs |
| 3 | Which device category generated the most revenue? | ✅ Desktop, 208 815 $ (57,66 %) |
| 4 | What are the top 5 products by revenue in January 2021? | ✅ 5 produits identiques |

**Boucle analyste / critique : validée.** Cinq tests supplémentaires couvrent chacun un risque différent : chiffre simple, période hors données, définition métier (panier moyen) et deux erreurs injectées volontairement dans l'analyste. Le critique a bloqué un chiffre gonflé de 5 % et l'a fait corriger au tour suivant. Le test d'arrondi a révélé une règle trop permissive, qui a été durcie.

**Rapport mensuel : validé après trois itérations.** Les deux premiers rapports avaient des chiffres justes, mais des erreurs de sens (« 1 975 achats » au lieu de 1 975 acheteurs, un classement généralisé à tort). Avec les règles renforcées et un critique sur Gemini Flash, le troisième essai a été refusé une fois pour trois erreurs, corrigé au tour suivant, puis validé.

---

## Données

Le projet utilise le jeu de données public **Google Analytics 4 de la Google Merchandise Store**, la boutique en ligne officielle de Google :

- table : `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` ;
- une table par jour, du 1er novembre 2020 au 31 janvier 2021 ;
- une ligne par événement (vue de page, ajout au panier, achat…) ;
- données anonymisées (« obfuscated ») par Google.

L'accès passe par le bac à sable BigQuery, sans frais. Filtrer les tables quotidiennes avec `_TABLE_SUFFIX` réduit fortement le volume lu : 53 Mo pour toute la période contre 14,8 Mo pour janvier seul, sur une requête de comptage par événement.

---

## Structure du projet

```
ga4-analyst-agent
├── ga4_agent/
│   ├── __init__.py
│   ├── agent.py          # boucle analyste / critique (LoopAgent)
│   ├── prompts.py        # instructions des deux agents
│   ├── tools.py          # outil run_sql et ses contrôles
│   └── .env.example      # modèle de configuration
├── ga4_report_agent/
│   ├── __init__.py
│   ├── agent.py          # pipeline de rapport (Sequential, Parallel, Loop)
│   └── prompts.py        # instructions des 3 analystes, du rédacteur et du critique
├── eval/
│   └── eval_questions.md # jeu d'évaluation
├── docs/images/          # schémas du README
├── test_bigquery.py      # test de connexion Python vers BigQuery
├── test_tools.py         # tests des contrôles de run_sql
└── requirements.txt
```

---

## Installation

**Prérequis :** Python 3.10 ou plus, un projet Google Cloud (le bac à sable BigQuery suffit), [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) et une clé API [Google AI Studio](https://aistudio.google.com/).

**1. Cloner le dépôt et installer les dépendances**

```bash
git clone https://github.com/merjart/ga4-analyst-agent.git
cd ga4-analyst-agent
python -m venv .venv
.venv\Scripts\activate          # Windows ; sous macOS ou Linux : source .venv/bin/activate
pip install -r requirements.txt
```

**2. Autoriser Python à interroger BigQuery**

```bash
gcloud auth application-default login
gcloud auth application-default set-quota-project VOTRE_ID_DE_PROJET
```

**3. Configurer l'agent**

Copier `ga4_agent/.env.example` en `ga4_agent/.env`, puis y renseigner la clé API et l'ID du projet. Copier ensuite ce `.env` dans `ga4_report_agent/` : chaque application lit son propre fichier. Les fichiers `.env` sont exclus du dépôt par le `.gitignore`.

**4. Vérifier la connexion, puis l'outil**

```bash
python test_bigquery.py
python test_tools.py
```

**5. Lancer l'agent**

```bash
adk web                    # interface web : choisir ga4_agent ou ga4_report_agent
adk run ga4_agent          # questions-réponses dans le terminal
adk run ga4_report_agent   # rapport mensuel dans le terminal
```

Si la commande `adk` est bloquée par une stratégie de sécurité Windows, la même commande fonctionne avec `python -m google.adk.cli web`.

---

## Limites connues

- **Données anonymisées** : certains identifiants de commande sont remplacés par une valeur générique, ce qui peut sous-estimer légèrement le nombre de commandes distinctes. Les revenus ne sont pas concernés.
- **Période fixe** : les données s'arrêtent au 31 janvier 2021, et l'agent refuse de répondre au-delà.
- **Disponibilité du modèle** : en cas de forte demande sur Gemini (erreur 503), les nouvelles tentatives automatiques peuvent ne pas suffire.
- **Le critique reste un modèle** : il vérifie bien l'existence des chiffres, moins bien leur sens. Dans un rapport validé, « 7 113 ajouts » désigne encore 7 113 visiteurs ayant ajouté au panier. Une vérification humaine reste utile avant diffusion.
- **Quotas de l'offre gratuite** : trois agents en parallèle multiplient les appels au modèle et peuvent déclencher des erreurs 429.
- **Contrôle lecture seule par mots-clés** : il bloque les requêtes de modification, mais peut aussi refuser une requête qui contient l'un de ces mots dans un texte entre guillemets.

---

## Prochaines étapes

- [x] Outil `run_sql` sécurisé et testé
- [x] Agent analyste avec instruction structurée, 4 réponses exactes sur 4
- [x] Boucle analyste / critique implémentée
- [x] Valider la boucle analyste / critique, y compris par injection d'erreurs
- [x] Rapport mensuel : 3 analystes en parallèle, rédacteur sans outils, critique renforcé
- [ ] Étendre le jeu d'évaluation à une vingtaine de questions
- [ ] Tableau de bord Looker Studio branché sur les mêmes données
- [ ] Exposer `run_sql` comme serveur MCP, utilisable par d'autres agents

---

## Compétences mises en œuvre

| Domaine | Ce que montre le projet |
|---|---|
| IA agentique | Agents Google ADK, outil Python avec `ToolContext`, workflows `SequentialAgent`, `ParallelAgent` et `LoopAgent`, état de session partagé sans collision |
| IA générative | Instruction structurée, paramétrage du modèle, garde-fous contre les hallucinations, choix du modèle selon le rôle |
| Évaluation | Vérification indépendante de chaque réponse, jeu de tests par type de risque, injection d'erreurs |
| SQL et BigQuery | `UNNEST`, fonctions de fenêtre, tables partitionnées par date, maîtrise du volume lu |
| Google Cloud | Projet GCP, bac à sable BigQuery, gcloud CLI, identifiants ADC |
| Qualité logicielle | Tests des contrôles, secrets hors du dépôt, historique Git par composant |

---

**Auteure :** Meriem Jarti, Data & AI Analyst · [github.com/merjart](https://github.com/merjart)
