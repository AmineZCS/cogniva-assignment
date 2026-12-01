from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: str = ""
    llm_model: str = "gemini-3.1-flash-lite"
    database_url: str = "postgresql+psycopg://invoices:invoices@localhost:5432/invoices"


def get_settings() -> Settings:
    return Settings()
