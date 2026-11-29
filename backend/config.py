from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "ChaosPilot"
    APP_VERSION: str = "0.1.0"
    DATABASE_URL: str = "sqlite:///./chaospilot.db"

    REQUEST_TIMEOUT_MS: int = 500
    MAX_RETRIES: int = 3
    DEFAULT_SEED: int = 42
    DEFAULT_TOTAL_REQUESTS: int = 3000

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()