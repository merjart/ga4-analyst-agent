import os
import re

from google.cloud import bigquery
from google.adk.tools.tool_context import ToolContext

MAX_BYTES = 1_000_000_000   # 1 Go maximum lu par requête
MAX_ROWS = 100              # 100 lignes maximum renvoyées à l'agent
FORBIDDEN = r"\b(INSERT|UPDATE|DELETE|MERGE|DROP|CREATE|ALTER|TRUNCATE)\b"

_client = None


def _get_client() -> bigquery.Client:
    """Creates the BigQuery client once, then reuses it."""
    global _client
    if _client is None:
        _client = bigquery.Client(project=os.getenv("BQ_PROJECT_ID"))
    return _client


def _to_json_value(value):
    """Converts BigQuery values (dates, decimals...) into simple types."""
    if value is None or isinstance(value, (int, float, str, bool)):
        return value
    return str(value)


def run_sql(query: str, tool_context: ToolContext = None) -> dict:
    """Runs a read-only SQL query on the GA4 e-commerce dataset in BigQuery.

    Use this tool to get real numbers. Never invent figures.

    Args:
        query: A BigQuery Standard SQL query starting with SELECT or WITH.

    Returns:
        A dict with "status". On success: "rows", "row_count" and
        "bytes_processed". On error: a "message" explaining what to fix.
    """
    cleaned = query.strip().upper()

    # Contrôle 1 : lecture seule
    if not cleaned.startswith(("SELECT", "WITH")):
        return {"status": "error", "message": "Only SELECT or WITH queries are allowed."}
    if re.search(FORBIDDEN, cleaned):
        return {"status": "error", "message": "This query tries to modify data. Only read-only queries are allowed."}

    client = _get_client()

    # Contrôle 2 : dry run (requête valide ? combien de données ?)
    try:
        dry_job = client.query(
            query,
            job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False),
        )
    except Exception as error:
        return {"status": "error", "message": f"Invalid SQL: {error}"}

    if dry_job.total_bytes_processed > MAX_BYTES:
        return {
            "status": "error",
            "message": "The query reads too much data. Filter the dates with _TABLE_SUFFIX and select fewer columns.",
        }

    # Exécution réelle, avec une limite imposée par BigQuery lui-même
    try:
        job = client.query(
            query,
            job_config=bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES),
        )
        rows = [
            {key: _to_json_value(value) for key, value in row.items()}
            for row in job.result(max_results=MAX_ROWS)
        ]
    except Exception as error:
        return {"status": "error", "message": f"Query failed: {error}"}

    # Contrôle 3 : résultat non vide
    if not rows:
        return {"status": "error", "message": "The query returned no rows. Check the filters and dates."}

        # Garder une trace de la requête et de son résultat, pour le critique
    if tool_context is not None:
        entry = {"query": query, "rows": rows}
        log = tool_context.state.get("temp:query_log", [])
        tool_context.state["temp:query_log"] = log + [entry]

        # Journal propre à chaque agent : quand plusieurs agents tournent en
        # parallèle, aucun ne peut écraser les requêtes d'un autre
        agent_key = f"temp:query_log_{tool_context.agent_name}"
        agent_log = tool_context.state.get(agent_key, [])
        tool_context.state[agent_key] = agent_log + [entry]
    return {
        "status": "success",
        "row_count": len(rows),
        "bytes_processed": dry_job.total_bytes_processed,
        "rows": rows,
    }