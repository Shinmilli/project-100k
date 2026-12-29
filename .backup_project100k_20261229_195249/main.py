cat > main.py <<'PY'
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from agents.ceo import analyze_opportunity
from core.config import settings
from core.usage import check_daily_limit
from integrations.supabase_client import get_supabase

app = FastAPI(title="Project 100K", version="0.2.0")


class AnalyzeRequest(BaseModel):
    problem: str = Field(min_length=10, max_length=3000)
    target_customer: str = Field(min_length=2, max_length=500)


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


@app.post("/api/ceo/analyze")
def ceo_analyze(request: AnalyzeRequest):
    if not settings.openai_api_key:
        raise HTTPException(
            status_code=503,
            detail="OpenAI is not configured.",
        )

    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise HTTPException(
            status_code=503,
            detail="Supabase is not configured.",
        )

    db = None
    run_id = None

    try:
        db = get_supabase()

        # Check daily AI call limit before calling the model.
        allowed, used = check_daily_limit()

        if not allowed:
            raise HTTPException(
                status_code=429,
                detail="Daily AI call limit reached.",
            )

        # Record the start of this agent run.
        run_result = db.table("agent_runs").insert({
            "agent_name": "ceo",
            "status": "started",
            "input_summary": (
                f"Problem: {request.problem[:500]} | "
                f"Target: {request.target_customer[:200]}"
            ),
        }).execute()

        run_id = run_result.data[0]["id"]

        # Run AI analysis.
        analysis = analyze_opportunity(
            problem=request.problem,
            target_customer=request.target_customer,
        )

        if analysis.get("warning") or "raw_analysis" in analysis:
            raise ValueError("AI returned invalid JSON.")

        decision = analysis.get("decision")
        if decision not in {"test", "revise", "reject"}:
            raise ValueError("AI returned an invalid decision.")

        # Save the opportunity.
        opportunity_result = db.table("opportunities").insert({
            "problem": request.problem,
            "target_customer": request.target_customer,
            "analysis": analysis,
            "decision": decision,
        }).execute()

        opportunity_id = opportunity_result.data[0]["id"]

        # Mark the run as successful.
        db.table("agent_runs").update({
            "status": "succeeded",
            "output_summary": (
                f"Decision: {decision} | "
                f"Opportunity ID: {opportunity_id}"
            ),
        }).eq("id", run_id).execute()

        return {
            "status": "success",
            "opportunity_id": opportunity_id,
            "decision": decision,
            "analysis": analysis,
            "daily_calls_used_before_request": used,
            "daily_call_limit": settings.max_daily_ai_calls,
        }

    except HTTPException:
        raise

    except Exception as exc:
        # Store a safe failure record; never return provider secrets.
        if db is not None and run_id is not None:
            try:
                db.table("agent_runs").update({
                    "status": "failed",
                    "output_summary": f"Error type: {type(exc).__name__}",
                }).eq("id", run_id).execute()
            except Exception:
                pass

        raise HTTPException(
            status_code=502,
            detail=f"AI analysis failed: {type(exc).__name__}",
        ) from exc
PY