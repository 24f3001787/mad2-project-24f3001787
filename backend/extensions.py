from flask_sqlalchemy import SQLAlchemy
from redis import Redis
db = SQLAlchemy()
redis_client = Redis.from_url(
    "redis://localhost:6379/0",
    decode_responses=True
)
