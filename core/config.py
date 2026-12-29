from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    max_daily_ai_calls: int = 10
    max_output_tokens: int = 1200
    app_env: str = "local"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
