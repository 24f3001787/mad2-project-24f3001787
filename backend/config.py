
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "trekking-development-key")

    SQLALCHEMY_DATABASE_URI = (
        f"sqlite:///{(BASE_DIR / 'trekking.db').as_posix()}"
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    REDIS_URL = "redis://localhost:6379/0"
