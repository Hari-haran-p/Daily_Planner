from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from app.config import get_settings

settings = get_settings()

_is_supabase = "supabase.com" in settings.database_url or "supabase.co" in settings.database_url

# asyncpg connect_args for Supabase:
# - ssl="require" — Supabase mandates TLS
# - prepared_statement_cache_size=0 — required when using pgBouncer / session pooler
_connect_args = {"ssl": "require", "prepared_statement_cache_size": 0} if _is_supabase else {}

engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
    connect_args=_connect_args,
)

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
