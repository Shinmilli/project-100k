from supabase import create_client
from core.config import settings


def get_supabase():
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise RuntimeError("Supabase credentials are not configured in .env")
    # This key has elevated privileges. Never expose it to frontend/browser code.
    return create_client(settings.supabase_url, settings.supabase_service_role_key)
