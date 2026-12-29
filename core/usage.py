from datetime import datetime, timezone

from integrations.supabase_client import get_supabase
from core.config import settings


def check_daily_limit() -> tuple[bool, int]:
    """Check the number of CEO runs started since UTC midnight."""
    db = get_supabase()

    now = datetime.now(timezone.utc)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)

    result = (
        db.table("agent_runs")
        .select("id", count="exact")
        .eq("agent_name", "ceo")
        .gte("created_at", midnight.isoformat())
        .execute()
    )

    used = result.count or 0
    return used < settings.max_daily_ai_calls, used
