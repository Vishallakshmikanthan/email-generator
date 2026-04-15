from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    app_name: str = "Email Automation System"
    debug: bool = False
    
    database_url: str = "postgresql://user:password@localhost/email_automation"
    sendgrid_api_key: str = ""
    sendgrid_from_email: str = "noreply@example.com"
    
    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()
