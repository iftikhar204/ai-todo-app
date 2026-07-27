#!/usr/bin/env sh
set -e

echo "Waiting for database at ${DATABASE_URL:-<unset>}..."
python - <<'PY'
import asyncio, os, sys
import asyncpg

url = os.environ.get("DATABASE_URL", "")
# asyncpg wants a plain postgres:// DSN (no +asyncpg driver suffix).
dsn = url.replace("postgresql+asyncpg", "postgresql")

async def wait():
    for attempt in range(30):
        try:
            conn = await asyncpg.connect(dsn=dsn)
            await conn.close()
            print("Database is ready.")
            return
        except Exception as exc:
            print(f"  db not ready ({attempt+1}/30): {exc}")
            await asyncio.sleep(2)
    print("Database never became ready", file=sys.stderr)
    sys.exit(1)

asyncio.run(wait())
PY

echo "Applying migrations..."
alembic upgrade head

echo "Starting API..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
