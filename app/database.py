import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()

# SQLite needs no setup; a hosted database can be set with DATABASE_URL
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///pulsewatch.db")
options = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=options, pool_pre_ping=True)
SessionLocal = sessionmaker(engine)


class Base(DeclarativeBase):
    pass


def get_db():
    """Give each request its own database session and always close it."""
    with SessionLocal() as db:
        yield db
