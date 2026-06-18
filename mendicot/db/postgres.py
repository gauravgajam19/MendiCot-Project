import os
import asyncio
import logging
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import declarative_base

logger = logging.getLogger(__name__)

from urllib.parse import urlparse, urlunparse

# Default to a local postgres instance if not provided
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/mendicot")

def normalize_database_url(url: str) -> str:
    if not url:
        return ""
    try:
        parsed = urlparse(url)
        if parsed.scheme in ("postgres", "postgresql", "postgresql+psycopg2"):
            parsed = parsed._replace(scheme="postgresql+psycopg")
        return urlunparse(parsed)
    except Exception:
        # Fallback to simple string replacement if parsing fails
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+psycopg://", 1)
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        if url.startswith("postgresql+psycopg2://"):
            return url.replace("postgresql+psycopg2://", "postgresql+psycopg://", 1)
        return url

DATABASE_URL = normalize_database_url(DATABASE_URL)

# Create the async engine
engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    pool_size=20,
    max_overflow=10,
    pool_timeout=30,
    pool_pre_ping=True
)

# Create an async session factory
AsyncSessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)

# Declarative base for models
Base = declarative_base()

async def get_db_session():
    """Dependency for getting a database session in FastAPI routers."""
    async with AsyncSessionLocal() as session:
        yield session

async def init_db():
    """Initialize database tables with retries to handle serverless database cold starts."""
    max_retries = 5
    retry_delay = 2
    for attempt in range(1, max_retries + 1):
        try:
            logger.info(f"Connecting to database (attempt {attempt}/{max_retries})...")
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            logger.info("Database connection established and tables initialized successfully.")
            return
        except Exception as e:
            logger.warning(f"Database connection attempt {attempt} failed: {e}")
            if attempt == max_retries:
                logger.error("Max database connection retries reached. Raising exception.")
                raise
            await asyncio.sleep(retry_delay)

async def close_db():
    """Close the database connection pool."""
    await engine.dispose()

