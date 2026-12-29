from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from agents.ceo import analyze_opportunity
from core.config import settings

app = FastAPI(title="Project 100K", version="0.1.0")


class AnalyzeRequest(BaseModel):
    problem: str = Field(min_length=10, max_length=3000)
    target_customer: str = Field(min_length=2, max_length=500)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "project-100k",
        "environment": settings.app_env,
        "openai_configured": bool(settings.openai_api_key),
        "supabase_configured": bool(settings.supabase_url and settings.supabase_service_role_key),
    }


@app.post("/api/ceo/analyze")
def ceo_analyze(request: AnalyzeRequest):
    if not settings.openai_api_key:
        raise HTTPException(status_code=503, detail="OPENAI_API_KEY is not configured. Add it to .env.")
    try:
        return analyze_opportunity(
            problem=request.problem,
            target_customer=request.target_customer,
        )
    except Exception as exc:
        # Avoid returning secrets or raw provider details to clients.
        raise HTTPException(status_code=502, detail=f"AI analysis failed: {type(exc).__name__}") from exc
