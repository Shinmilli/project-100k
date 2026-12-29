import json
from openai import OpenAI

from core.config import settings


SYSTEM_PROMPT = """You are the cautious AI CEO of Project 100K.
Evaluate a business opportunity for a tiny, bootstrapped SaaS experiment.
Do not invent market statistics, customer interviews, revenue, or evidence.
Clearly separate assumptions from facts supplied by the user.
Prefer a tiny test that can be run for free or very cheaply.
Do not recommend spam, deceptive marketing, scraping private data, or bypassing platform rules.
Do not make purchases, contact people, publish content, or deploy anything.
Return valid JSON with these keys:
summary, customer_pain, proposed_solution, assumptions, risks,
validation_experiment, success_metric, decision.
decision must be one of: test, revise, reject.
"""


def analyze_opportunity(problem: str, target_customer: str) -> dict:
    client = OpenAI(api_key=settings.openai_api_key)
    response = client.responses.create(
        model=settings.openai_model,
        instructions=SYSTEM_PROMPT,
        input=(
            f"Problem/customer pain described: {problem}\n"
            f"Target customer: {target_customer}\n\n"
            "Assess this as an early hypothesis, not a proven opportunity."
        ),
        max_output_tokens=settings.max_output_tokens,
    )
    raw = response.output_text.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"raw_analysis": raw, "warning": "Model output was not valid JSON."}
