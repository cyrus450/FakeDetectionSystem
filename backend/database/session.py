import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Without an explicit role, libpq uses PGUSER or the local account.
DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://localhost/fake_detection_db"
)

engine = create_engine(
    DATABASE_URL,
    echo=False, hide_parameters=True
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


def get_db():
    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()