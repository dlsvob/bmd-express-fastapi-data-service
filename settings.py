from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # Service configuration
    MAX_QUERY_TIME: int = 300
    MAX_ROWS: int = 1_000_000
    ARROW_BATCH_SIZE: int = 50000

    # Development settings
    DEBUG: bool = False

    # Data access mode: 'pin' (Posit Connect) or 'filesystem' (Dokku/direct)
    DATA_MODE: str = 'filesystem'  # Default to filesystem for Dokku

    # Filesystem data path (for Dokku storage mount)
    DATA_PATH: str = './data'  # Default to local ./data directory (override with env var)

    # Query encryption key (Fernet key for encrypting query parameters)
    # Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    QUERY_ENCRYPTION_KEY: Optional[str] = None

    # Posit Connect will handle most environment configuration
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()