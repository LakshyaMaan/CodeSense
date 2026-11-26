#!/bin/sh
set -e

echo "[CodeSense Backend] Waiting for PostgreSQL readiness..."
python - << 'EOF'
import asyncio, os, sys
import asyncpg

async def wait_db():
    url = os.environ.get("DATABASE_URL", "")
    pg_url = url.replace("postgresql+asyncpg://", "postgresql://")
    for attempt in range(30):
        try:
            conn = await asyncpg.connect(pg_url)
            await conn.execute("SELECT 1")
            await conn.close()
            print("[CodeSense Backend] PostgreSQL is ready.")
            return
        except Exception as exc:
            print(f"[CodeSense Backend] Waiting for PostgreSQL ({attempt + 1}/30): {exc}")
            await asyncio.sleep(2)
    sys.exit(1)

asyncio.run(wait_db())
EOF

echo "[CodeSense Backend] Running Alembic database migrations..."
alembic upgrade head

echo "[CodeSense Backend] Starting FastAPI Uvicorn server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
