import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SQLALCHEMY_DATABASE_URI: str = os.environ.get("DATABASE_URL", "sqlite:///agentpulse.db")
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    REDIS_URL: str = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    LLM_API_KEY: str = os.environ.get("LLM_API_KEY", "")
    LLM_API_URL: str = os.environ.get("LLM_API_URL", "")
    ANOMALY_POLL_INTERVAL: int = int(os.environ.get("ANOMALY_POLL_INTERVAL", "60"))
    SLA_POLL_INTERVAL: int = int(os.environ.get("SLA_POLL_INTERVAL", "60"))
    TESTING: bool = False


class TestConfig(Config):
    TESTING: bool = True
    SQLALCHEMY_DATABASE_URI: str = "sqlite:///:memory:"
