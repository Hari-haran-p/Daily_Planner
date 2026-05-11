import asyncio
from logging.config import fileConfig
from sqlalchemy import pool, create_engine
from alembic import context

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

from app.database import Base
import app.models  # noqa

target_metadata = Base.metadata


def _get_sync_url() -> str:
    import os
    from dotenv import load_dotenv
    load_dotenv()
    return os.getenv("SYNC_DATABASE_URL") or config.get_main_option("sqlalchemy.url")


def run_migrations_offline():
    url = _get_sync_url()
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    url = _get_sync_url()
    is_supabase = url and ("supabase.com" in url or "supabase.co" in url)
    connect_args = {"sslmode": "require"} if is_supabase else {}

    connectable = create_engine(url, connect_args=connect_args, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
