print("starting", flush=True)

from sqlalchemy import create_engine, inspect, text
print("sqlalchemy imported", flush=True)

from app import models

_ = models
from app.db.session import Base
print("models imported", flush=True)

TEST_URL = "postgresql+psycopg://siteledger_app:Thvs07@localhost:5432/siteledger_test"
engine = create_engine(TEST_URL)

with engine.connect() as conn:
    db_name = conn.execute(text("SELECT current_database()")).scalar()
    print(f"connected to: {db_name}", flush=True)

Base.metadata.create_all(engine)
print("create_all done", flush=True)

tables = inspect(engine).get_table_names()
print(f"tables ({len(tables)}): {tables}", flush=True)
engine.dispose()
