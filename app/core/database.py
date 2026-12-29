"""Async engine, session factory and the per-request session dependency."""

from collections.abc import AsyncIterator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

engine = create_async_engine(settings.database_url, pool_pre_ping=True)


@event.listens_for(engine.sync_engine, "connect")
def _search_whole_course(connection, _record) -> None:
    """The vector index looks at the nearest passages of all courses and drops the other courses' ones afterwards,
    which could leave a small course with nothing. With this pgvector keeps looking until it has enough."""
    cursor = connection.cursor()
    try:
        cursor.execute("SET hnsw.iterative_scan = 'strict_order'")
        connection.commit()
    except Exception:  # pgvector before 0.8 does not know the setting
        connection.rollback()
    finally:
        cursor.close()


SessionFactory = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionFactory() as session:
        yield session
