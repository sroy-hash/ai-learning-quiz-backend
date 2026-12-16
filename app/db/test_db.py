import asyncio
from sqlalchemy import text
from app.db.session import engine


async def test_connection():
    try:
        async with engine.connect() as conn:
            result = await conn.execute(text("SELECT version()"))
            print("Database connected successfully!")
            print(result.scalar())

    except Exception as e:
        print("Database connection failed:", e)

    finally:
        await engine.dispose()


asyncio.run(test_connection())