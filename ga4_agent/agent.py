from google.adk.agents import Agent, LoopAgent
from google.adk.models import Gemini
from google.adk.tools import exit_loop
from google.genai import types

from .prompts import CRITIC_INSTRUCTION, SQL_ANALYST_INSTRUCTION
from .tools import run_sql

MODEL_NAME = "gemini-flash-lite-latest"
RETRY_OPTIONS = types.HttpRetryOptions(initial_delay=2, attempts=5)
STRICT = types.GenerateContentConfig(temperature=0)

sql_analyst = Agent(
    name="sql_analyst",
    model=Gemini(model=MODEL_NAME, retry_options=RETRY_OPTIONS),
    description="Writes and runs SQL queries on GA4 data, then writes the analysis.",
    instruction=SQL_ANALYST_INSTRUCTION,
    tools=[run_sql],
    output_key="temp:analysis",
    generate_content_config=STRICT,
)

critic = Agent(
    name="critic",
    model=Gemini(model=MODEL_NAME, retry_options=RETRY_OPTIONS),
    description="Checks that every number in the analysis comes from the raw query results.",
    instruction=CRITIC_INSTRUCTION,
    tools=[exit_loop],
    output_key="temp:critic_feedback",
    generate_content_config=STRICT,
)

root_agent = LoopAgent(
    name="ga4_analysis_loop",
    sub_agents=[sql_analyst, critic],
    max_iterations=3,
)