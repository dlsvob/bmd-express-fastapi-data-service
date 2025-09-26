from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # Service configuration
    MAX_QUERY_TIME: int = 300
    MAX_ROWS: int = 1_000_000
    ARROW_BATCH_SIZE: int = 50000

    # Development settings
    DEBUG: bool = False

    # Posit Connect will handle most environment configuration
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()