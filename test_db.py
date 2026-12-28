import asyncio
import os
import asyncpg
from dotenv import load_dotenv

load_dotenv()

async def main():
    url = os.getenv("DATABASE_URL")

    # asyncpg expects postgresql://, not postgresql+asyncpg://
    url = url.replace("postgresql+asyncpg://", "postgresql://", 1)

    try:
        conn = await asyncpg.connect(url)

        print("Database connected successfully!")

        tables = await conn.fetch("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_type = 'BASE TABLE'
            ORDER BY table_name;
        """)

        print(f"\nTotal tables found: {len(tables)}")

        for table in tables:
            print("-", table["table_name"])

        await conn.close()

    except Exception as e:
        print("\nDatabase connection failed!")
        print("Error:", e)

asyncio.run(main())
