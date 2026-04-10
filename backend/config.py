from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_database_url() -> str:
    base_dir = Path(__file__).resolve().parent
    db_dir = base_dir / "runtime"
    db_dir.mkdir(parents=True, exist_ok=True)
    db_path = (db_dir / "zera.db").resolve()
    return f"sqlite:///{db_path.as_posix()}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    secret_key: str = "change-me-in-production-use-openssl-rand-hex-32"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7
    database_url: str = _default_database_url()
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8765,http://127.0.0.1:8765,http://localhost:8002,http://127.0.0.1:8002,null"


settings = Settings()
