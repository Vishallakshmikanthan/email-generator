from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    app_name: str = "Email Automation System"
    debug: bool = False

    database_url: str = "sqlite:///./email_automation.db"
    sendgrid_api_key: str = ""
    sendgrid_from_email: str = "noreply@example.com"

    # Redis/Celery Configuration
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = ""
    celery_result_backend: str = ""

    # AI Review Configuration (Optional)
    ai_api_key: str = ""  # OpenRouter or other LLM API key

    # Demo Mode - simulate email sending without actually sending (for testing)
    demo_mode: bool = False

    class Config:
        env_file = ".env"
        case_sensitive = False

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Default broker/backend to redis_url if not explicitly set
        if not self.celery_broker_url:
            self.celery_broker_url = self.redis_url
        if not self.celery_result_backend:
            self.celery_result_backend = self.redis_url


@lru_cache()
def get_settings() -> Settings:
    return Settings()
