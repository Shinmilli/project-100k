from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from postgrest.exceptions import APIError

from agents.ceo import analyze_opportunity
from agents.researcher import (
    DailyLimitReached,
    NoResearchSignals,
    run_market_research,
)
from core.config import settings
from core.research_sources import collect_public_signals
from integrations.supabase_client import get_supabase

app = FastAPI(title="Project 100K", version="0.3.0")


class AnalyzeRequest(BaseModel):
    problem: str = Field(min_length=10, max_length=3000)
    target_customer: str = Field(min_length=2, max_length=500)


@app.get("/")
def root():
    return {
        "service": "project-100k",
        "version": app.version,
        "message": "Project 100K API is running. Open /docs for available actions.",
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "project-100k",
        "version": app.version,
        "environment": settings.app_env,
        "openai_configured": bool(settings.openai_api_key),
        "supabase_configured": bool(
            settings.supabase_url and settings.supabase_service_role_key
        ),
    }


@app.post("/api/research/preview")
def research_preview():
    """Collect public signals without calling OpenAI or writing to Supabase."""
    try:
        signals, source_status = collect_public_signals()
        return {
            "status": "success" if signals else "no_signals",
            "signals_collected": len(signals),
            "source_status": source_status,
            "signals": [
                {
                    "source": item["source"],
                    "source_type": item["source_type"],
                    "title": item["title"],
                    "url": item["url"],
                    "published_at": item.get("published_at"),
                    "content_preview": item.get("content", "")[:240],
                }
                for item in signals[:30]
            ],
            "note": "Preview only. No AI call, database write, purchase, or external contact was made.",
        }
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Source collection failed: {type(exc).__name__}",
        ) from exc


@app.post("/api/research/run")
def research_run():
    """Collect public market signals, ask AI to evaluate them, and save opportunities."""
    try:
        return run_market_research()
    except DailyLimitReached as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except NoResearchSignals as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Market research failed: {type(exc).__name__}",
        ) from exc


@app.get("/api/research/opportunities")
def research_opportunities(limit: int = 10):
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise HTTPException(status_code=503, detail="Supabase is not configured.")
    safe_limit = max(1, min(limit, 30))
    try:
        result = (
            get_supabase()
            .table("opportunities")
            .select("id,created_at,problem,target_customer,analysis,decision")
            .order("created_at", desc=True)
            .limit(safe_limit)
            .execute()
        )
        rows = [
            row for row in (result.data or [])
            if (row.get("analysis") or {}).get("kind") == "market_research"
        ]
        return {"count": len(rows), "opportunities": rows}
    except Exception as exc:
        if isinstance(exc, APIError) and exc.code == "PGRST205":
            raise HTTPException(
                status_code=503,
                detail=(
                    "Supabase table public.opportunities is missing from the schema cache. "
                    "Run migrations/001_initial.sql in the Supabase SQL Editor. "
                    "If the table already exists, run NOTIFY pgrst, 'reload schema'; "
                    "then retry."
                ),
            ) from exc
        raise HTTPException(
            status_code=502,
            detail=f"Could not read opportunities: {type(exc).__name__}",
        ) from exc


@app.get("/api/research/runs")
def research_runs(limit: int = 10):
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise HTTPException(status_code=503, detail="Supabase is not configured.")
    safe_limit = max(1, min(limit, 30))
    try:
        result = (
            get_supabase()
            .table("agent_runs")
            .select("id,created_at,agent_name,status,input_summary,output_summary")
            .eq("agent_name", "market_research")
            .order("created_at", desc=True)
            .limit(safe_limit)
            .execute()
        )
        return {"count": len(result.data or []), "runs": result.data or []}
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not read research runs: {type(exc).__name__}",
        ) from exc


@app.post("/api/ceo/analyze")
def ceo_analyze(request: AnalyzeRequest):
    if not settings.openai_api_key:
        raise HTTPException(
            status_code=503,
            detail="OPENAI_API_KEY is not configured. Add it to .env.",
        )
    try:
        return analyze_opportunity(
            problem=request.problem,
            target_customer=request.target_customer,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"AI analysis failed: {type(exc).__name__}",
        ) from exc
