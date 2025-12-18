import os
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlmodel import SQLModel
from sqlalchemy.orm import sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is not set")

if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

# Remove sslmode query param if present, as asyncpg handles it differently
if "?sslmode=" in DATABASE_URL:
    DATABASE_URL = DATABASE_URL.split("?sslmode=")[0]

ENGINE = create_async_engine(
    DATABASE_URL,
    echo=True,
    future=True,
    # Fix SSL configuration for Neon
    connect_args={
        "ssl": "require",
        "server_settings": {
            "sslmode": "require"
        }
    },
    # Add connection pooling settings
    pool_size=10,
    max_overflow=20,
    pool_timeout=30,
    pool_recycle=1800
)

async_session_maker = sessionmaker(
    ENGINE, class_=AsyncSession, expire_on_commit=False
)

async def create_db_and_tables():
    async with ENGINE.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)