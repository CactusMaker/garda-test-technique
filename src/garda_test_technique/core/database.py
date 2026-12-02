from sqlalchemy import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from .config import Settings

# Required settings are supplied by the environment or .env, not constructor args.
settings = Settings()  # pyright: ignore[reportCallIssue]

database_url = URL.create(
    drivername="postgresql+asyncpg",
    username=settings.db_user,
    password=settings.db_password.get_secret_value(),
    host=settings.db_host,
    port=settings.db_port,
    database=settings.db_name,
)

engine = create_async_engine(
    database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=0,
)

session_factory = async_sessionmaker(engine, expire_on_commit=False)
