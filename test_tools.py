from dotenv import load_dotenv

load_dotenv("ga4_agent/.env")

from ga4_agent.tools import run_sql

tests = {
    "1. Requête correcte": """
        SELECT event_name, COUNT(*) AS nb_events
        FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_202101*`
        GROUP BY event_name
        ORDER BY nb_events DESC
        LIMIT 3
    """,
    "2. Tentative de suppression": "DELETE FROM ma_table WHERE 1=1",
    "3. SQL invalide": "SELECT colonne_inexistante FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_202101*`",
    "4. Résultat vide": """
        SELECT event_name
        FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_202101*`
        WHERE event_name = 'evenement_qui_nexiste_pas'
    """,
}

for name, query in tests.items():
    result = run_sql(query)
    print(f"\n{name} -> {result['status']}")
    if result["status"] == "success":
        print(f"   {result['row_count']} lignes, {result['bytes_processed']} octets lus")
        print(f"   {result['rows']}")
    else:
        print(f"   {result['message'][:150]}")