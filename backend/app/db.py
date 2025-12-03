from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import os

POSTGRES_USER = os.getenv("POSTGRES_USER", "dev")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "dev")
POSTGRES_DB = os.getenv("POSTGRES_DB", "saasdb")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", 5432)

DATABASE_URL = f"postgresql+psycopg2://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

engine = create_engine(
    "postgresql://saas:saas@postgres:5432/saasdb"  # <- ici, change dev:dev
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
