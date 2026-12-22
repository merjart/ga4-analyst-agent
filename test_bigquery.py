"""Vérifie que Python peut interroger BigQuery avec les identifiants ADC.

Prérequis : `gcloud auth application-default login`, puis
`gcloud auth application-default set-quota-project <ID du projet>`.
"""

import os

from dotenv import load_dotenv
from google.cloud import bigquery

load_dotenv("ga4_agent/.env")

PROJECT_ID = os.getenv("BQ_PROJECT_ID")

client = bigquery.Client(project=PROJECT_ID)

query = """
SELECT event_name, COUNT(*) AS nb_events
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_202101*`
GROUP BY event_name
ORDER BY nb_events DESC
LIMIT 5
"""

for row in client.query(query).result():
    print(row.event_name, row.nb_events)
