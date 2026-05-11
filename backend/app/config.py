from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://postgres:password@localhost:5432/daily_planner"
    sync_database_url: str = "postgresql://postgres:password@localhost:5432/daily_planner"
    secret_key: str = "jhbfpvfbvpfssvbvbwbvrpwvbre"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    google_api_key: str = ""

    # Legacy fields kept for backwards compat with existing .env files
    country_code: str = "IN"

    faiss_index_dir: str = "./faiss_indexes"
    uploads_dir: str = "./uploads"

    class Config:
        env_file = ".env"


@lru_cache
def get_settings() -> Settings:
    return Settings()
