import psycopg
from app.core.config import settings

url = settings.test_database_url.replace("postgresql+psycopg://", "postgresql://")
conn = psycopg.connect(url, autocommit=True)
rows = conn.execute(
    "select pid, state, xact_start, left(query, 60) "
    "from pg_stat_activity where datname='siteledger_test' and pid<>pg_backend_pid()"
).fetchall()
for r in rows:
    print(r)
if not rows:
    print("no other connections")
