"""Market-demand research cycle for Project 100K."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from openai import OpenAI

from core.config import settings
from core.json_tools import parse_json_object
from core.research_sources import collect_public_signals
from integrations.supabase_client import get_supabase


SYSTEM_PROMPT = """You are the evidence-first market research analyst for Project 100K.
Your job is to find small, specific problems that might support a bootstrapped SaaS.

Rules:
- Use only the supplied signal records as evidence. Never invent interviews, customers,
  market sizes, search volumes, revenue, competitor facts, or statistics.
- Treat news articles as trend/context evidence, NOT as proof that a customer will pay.
- Community comments/posts are anecdotal evidence, not representative research.
- Separate observed evidence, inference, and assumptions.
- If evidence is weak, say so and recommend more research instead of pretending certainty.
- Prefer narrow B2B workflows, recurring pains, clear buyer roles, and small MVPs.
- Do not recommend spam, unsolicited mass messaging, deceptive marketing, or rule-bypassing.
- Do not purchase, contact customers, publish content, deploy, or spend money.
- Return only valid JSON. No markdown fences.

Required JSON shape:
{
  "executive_summary": "...",
  "data_limitations": ["..."],
  "top_opportunities": [
    {
      "problem": "specific problem in one sentence",
      "target_customer": "specific buyer/user",
      "customer_pain": "what appears painful and why",
      "evidence_refs": ["S001"],
      "evidence_strength": "low|medium|high",
      "assumptions": ["..."],
      "existing_alternatives_to_check": ["..."],
      "pricing_hypothesis": "hypothesis only; no unsupported market-price claim",
      "mvp_scope": ["..."],
      "validation_experiment": "small test with no paid advertising",
      "success_metric": "observable pass/fail metric",
      "risks": ["..."],
      "decision": "test|revise|reject"
    }
  ],
  "next_actions": ["..."]
}

Return at most 3 opportunities. Evidence refs must be IDs from the input only.
If no idea is supported, return an empty top_opportunities array.
"""


class DailyLimitReached(Exception):
    pass


class NoResearchSignals(Exception):
    pass


def _utc_midnight() -> str:
    now = datetime.now(timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()


def _daily_calls_used(db, agent_name: str) -> int:
    result = (
        db.table("agent_runs")
        .select("id", count="exact")
        .eq("agent_name", agent_name)
        .gte("created_at", _utc_midnight())
        .execute()
    )
    return int(result.count or 0)


def run_market_research() -> dict[str, Any]:
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured")
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise RuntimeError("Supabase credentials are not configured")

    # Collect public evidence before spending an AI call.
    signals, source_status = collect_public_signals()
    if not signals:
        raise NoResearchSignals(
            "No signals were collected. Check source connectivity and try again."
        )

    # Keep the MVP conservative: at most two research model calls per UTC day,
    # even if MAX_DAILY_AI_CALLS is configured higher.
    configured_limit = max(0, int(settings.max_daily_ai_calls))
    daily_limit = min(configured_limit, 2)
    db = get_supabase()
    agent_name = "market_research"
    used = _daily_calls_used(db, agent_name)
    if used >= daily_limit:
        raise DailyLimitReached(
            f"Market research daily limit reached ({used}/{daily_limit}, UTC)."
        )

    batch_id = str(uuid4())
    run_result = db.table("agent_runs").insert(
        {
            "agent_name": agent_name,
            "status": "started",
            "input_summary": f"Collected {len(signals)} public signals; batch={batch_id}",
        }
    ).execute()
    run_rows = run_result.data or []
    if not run_rows:
        raise RuntimeError("Could not create agent run record")
    run_id = run_rows[0]["id"]

    indexed_signals = []
    for index, signal in enumerate(signals, start=1):
        indexed_signals.append(
            {
                "ref": f"S{index:03d}",
                "source": signal["source"],
                "source_type": signal["source_type"],
                "title": signal["title"],
                "content": signal["content"][:1000],
                "url": signal["url"],
                "published_at": signal.get("published_at"),
                "metadata": signal.get("metadata", {}),
            }
        )

    try:
        client = OpenAI(api_key=settings.openai_api_key)
        response = client.responses.create(
            model=settings.openai_model,
            instructions=SYSTEM_PROMPT,
            input=(
                "Analyze these recent public market signals. Find at most three testable "
                "customer problems. Do not infer willingness to pay from mentions alone.\n\n"
                + json.dumps(indexed_signals, ensure_ascii=False)
            ),
            max_output_tokens=min(max(settings.max_output_tokens, 800), 2200),
        )
        report = parse_json_object(response.output_text)
        opportunities = report.get("top_opportunities", [])[:3]
        refs = {item["ref"]: item for item in indexed_signals}
        saved_ids: list[int] = []

        for candidate in opportunities:
            if not isinstance(candidate, dict):
                continue
            decision_raw = candidate.get("decision", "revise")
            decision = decision_raw if decision_raw in {"test", "revise", "reject"} else "revise"
            evidence_refs = candidate.get("evidence_refs", [])
            evidence = [refs[ref] for ref in evidence_refs if ref in refs]
            analysis = {
                "kind": "market_research",
                "research_batch_id": batch_id,
                "customer_pain": str(candidate.get("customer_pain", ""))[:3000],
                "evidence": evidence,
                "evidence_strength": candidate.get("evidence_strength", "low"),
                "assumptions": candidate.get("assumptions", []),
                "existing_alternatives_to_check": candidate.get("existing_alternatives_to_check", []),
                "pricing_hypothesis": candidate.get("pricing_hypothesis", ""),
                "mvp_scope": candidate.get("mvp_scope", []),
                "validation_experiment": candidate.get("validation_experiment", ""),
                "success_metric": candidate.get("success_metric", ""),
                "risks": candidate.get("risks", []),
                "data_limitations": report.get("data_limitations", []),
                "source_count_collected": len(indexed_signals),
            }
            insert_result = db.table("opportunities").insert(
                {
                    "problem": str(candidate.get("problem", "Unspecified problem"))[:3000],
                    "target_customer": str(candidate.get("target_customer", "Unspecified customer"))[:500],
                    "analysis": analysis,
                    "decision": decision,
                }
            ).execute()
            if insert_result.data:
                saved_ids.append(insert_result.data[0]["id"])

        result_payload = {
            "status": "success",
            "research_batch_id": batch_id,
            "agent_run_id": run_id,
            "signals_collected": len(indexed_signals),
            "source_status": source_status,
            "opportunities_saved": len(saved_ids),
            "opportunity_ids": saved_ids,
            "report": report,
            "daily_research_calls_used_including_this_run": used + 1,
            "daily_research_call_limit": daily_limit,
        }

        db.table("agent_runs").update(
            {
                "status": "succeeded",
                "output_summary": (
                    f"Collected {len(indexed_signals)} signals; "
                    f"saved {len(saved_ids)} opportunities; batch={batch_id}"
                ),
            }
        ).eq("id", run_id).execute()
        return result_payload

    except Exception as exc:
        try:
            db.table("agent_runs").update(
                {
                    "status": "failed",
                    "output_summary": f"Error type: {type(exc).__name__}",
                }
            ).eq("id", run_id).execute()
        except Exception:
            pass
        raise
