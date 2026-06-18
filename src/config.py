import logging

from dotenv import load_dotenv
from pydantic_settings import BaseSettings

from src.constants import Environment

load_dotenv()


class Config(BaseSettings):
    ENVIRONMENT: Environment = Environment.DEVELOPMENT
    DISABLE_API_DOCS_IN_PROD: bool = True

    APP_NAME: str = "FastAPI App"
    APP_VERSION: str = "0.1.0"
    ROOT_PATH: str = ""

    CORS_ORIGINS: list[str] = []
    CORS_HEADERS: list[str] = ["*"]
    CORS_METHODS: list[str] = ["*"]
    CORS_CREDENTIALS: bool = True

    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "sqlite:///sqlite.db"

    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"


settings = Config()

logging.basicConfig(level=settings.LOG_LEVEL.upper())
