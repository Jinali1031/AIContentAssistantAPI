from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "AI Content Assistant API"
    APP_VERSION: str = "1.0.0"
    OPENAI_API_KEY: str
    OPENAI_MODEL: str = "gpt-4.1-mini"
    API_ACCESS_KEY: str
    RATE_LIMIT_REQUESTS: int = 10
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    USAGE_DB_PATH: str = "usage.db"
    MODEL_PRICING: dict[str, dict[str, str]] = Field(
        default_factory=lambda: {
            "gpt-4.1-mini": {
                "input_per_million": "0.40",
                "output_per_million": "1.60",
            }
        }
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
