"""Pipeline de rapport mensuel : 3 analyses en parallèle, puis rédaction relue par un critique."""

from google.adk.agents import Agent, LoopAgent, ParallelAgent, SequentialAgent
from google.adk.models import Gemini
from google.adk.tools import exit_loop
from google.genai import types

from ga4_agent.tools import run_sql

from .prompts import (
    FUNNEL_ANALYST_INSTRUCTION,
    PRODUCT_ANALYST_INSTRUCTION,
    REPORT_CRITIC_INSTRUCTION,
    REPORT_WRITER_INSTRUCTION,
    TRAFFIC_ANALYST_INSTRUCTION,
)

MODEL_NAME = "gemini-flash-lite-latest"
RETRY_OPTIONS = types.HttpRetryOptions(initial_delay=2, attempts=5)
STRICT = types.GenerateContentConfig(temperature=0)


def make_model() -> Gemini:
    """Same model and retry settings for every agent."""
    return Gemini(model=MODEL_NAME, retry_options=RETRY_OPTIONS)


# 1. Trois analystes indépendants, lancés en même temps
traffic_analyst = Agent(
    name="traffic_analyst",
    model=make_model(),
    description="Analyses where the visitors come from.",
    instruction=TRAFFIC_ANALYST_INSTRUCTION,
    tools=[run_sql],
    output_key="temp:analysis_traffic",
    generate_content_config=STRICT,
)

funnel_analyst = Agent(
    name="funnel_analyst",
    model=make_model(),
    description="Analyses the purchase funnel and its conversion rates.",
    instruction=FUNNEL_ANALYST_INSTRUCTION,
    tools=[run_sql],
    output_key="temp:analysis_funnel",
    generate_content_config=STRICT,
)

product_analyst = Agent(
    name="product_analyst",
    model=make_model(),
    description="Analyses the best-selling products.",
    instruction=PRODUCT_ANALYST_INSTRUCTION,
    tools=[run_sql],
    output_key="temp:analysis_products",
    generate_content_config=STRICT,
)

parallel_analyses = ParallelAgent(
    name="parallel_analyses",
    sub_agents=[traffic_analyst, funnel_analyst, product_analyst],
)

# 2. Rédaction du rapport (sans accès à BigQuery), relue par un critique
report_writer = Agent(
    name="report_writer",
    model=make_model(),
    description="Writes the monthly report from the three analyses only.",
    instruction=REPORT_WRITER_INSTRUCTION,
    output_key="temp:report",
    generate_content_config=STRICT,
)

report_critic = Agent(
    name="report_critic",
    model=Gemini(model="gemini-flash-latest", retry_options=RETRY_OPTIONS),
    description="Checks every figure of the report against the raw query results.",
    instruction=REPORT_CRITIC_INSTRUCTION,
    tools=[exit_loop],
    output_key="temp:report_feedback",
    generate_content_config=STRICT,
)

report_review_loop = LoopAgent(
    name="report_review_loop",
    sub_agents=[report_writer, report_critic],
    max_iterations=3,
)

root_agent = SequentialAgent(
    name="monthly_report_pipeline",
    description="Builds a verified monthly marketing report from GA4 data.",
    sub_agents=[parallel_analyses, report_review_loop],
)
