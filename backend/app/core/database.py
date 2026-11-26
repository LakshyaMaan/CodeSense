# Backward-compatibility bridge for app.core.database
from app.db.base import Base
from app.db.session import engine, AsyncSessionLocal, get_db_session

__all__ = ["Base", "engine", "AsyncSessionLocal", "get_db_session"]
