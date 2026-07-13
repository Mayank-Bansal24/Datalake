import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

DATABASE_URL = (
    f"postgresql+asyncpg://{os.getenv('APP_POSTGRES_USER', 'loanuser')}:"
    f"{os.getenv('APP_POSTGRES_PASSWORD', 'loanpass2025')}@"
    f"{os.getenv('APP_POSTGRES_HOST', 'localhost')}:"
    f"{os.getenv('APP_POSTGRES_PORT', '5432')}/"
    f"{os.getenv('APP_POSTGRES_DB', 'loandb')}"
)

engine = create_async_engine(DATABASE_URL, echo=False, pool_pre_ping=True, pool_size=10)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
