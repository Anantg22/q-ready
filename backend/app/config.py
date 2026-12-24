from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = Field(default="development", alias="APP_ENV")
    database_url: str = Field(default="sqlite:///./q_ready.db", alias="DATABASE_URL")
    backend_cors_origins: str = Field(
        default="http://localhost:3000",
        alias="BACKEND_CORS_ORIGINS",
    )
    report_output_dir: str = Field(default="./generated_reports", alias="REPORT_OUTPUT_DIR")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    # Full path to the openssl program; found automatically when unset.
    openssl_path: str | None = Field(default=None, alias="OPENSSL_PATH")
    # Planning assumption for Mosca's inequality (year a quantum computer could break RSA/ECC).
    quantum_threat_year: int = Field(default=2035, alias="QUANTUM_THREAT_YEAR")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.backend_cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()