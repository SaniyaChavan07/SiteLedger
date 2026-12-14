"""
Safe data reset for Shree Jay Ganesh Enterprises.

Clears all business/operational data in foreign-key-safe order.
Preserves:
  - Database schema
  - Alembic migration history
  - Admin user account (role = ADMIN)

Removes:
  - All site_assignments
  - All notifications
  - All attachments
  - All expense_approval_events
  - All payments
  - All expense_items
  - All expenses
  - All budgets
  - All contracts
  - All audit_logs
  - All suppliers
  - All expense_categories
  - All materials
  - All sites
  - All site_types
  - All SITE_OPERATOR users
"""

import psycopg

CONN_STR = "host=localhost dbname=siteledger_db user=siteledger_app password=Thvs07"

DELETE_ORDER = [
    "site_assignments",
    "notifications",
    "attachments",
    "expense_approval_events",
    "payments",
    "expense_items",
    "expenses",
    "budgets",
    "contracts",
    "audit_logs",
    "suppliers",
    "materials",
    "expense_categories",
    "sites",
    "site_types",
]

def run():
    conn = psycopg.connect(CONN_STR)
    try:
        with conn.transaction():
            cur = conn.cursor()

            # Show what will be deleted
            print("Tables to clear:")
            for table in DELETE_ORDER:
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                count = cur.fetchone()[0]
                print(f"  {table}: {count} rows")

            # Remove SITE_OPERATOR users
            cur.execute("SELECT COUNT(*) FROM users WHERE role = 'SITE_OPERATOR'")
            op_count = cur.fetchone()[0]
            print(f"  users (SITE_OPERATOR only): {op_count} rows")

            print("\nExecuting reset...")

            for table in DELETE_ORDER:
                cur.execute(f"DELETE FROM {table}")
                print(f"  Cleared: {table}")

            # Remove operator users only
            cur.execute("DELETE FROM users WHERE role = 'SITE_OPERATOR'")
            print(f"  Cleared: users (SITE_OPERATOR)")

            # Verify admin preserved
            cur.execute("SELECT id, full_name, email, role FROM users")
            remaining = cur.fetchall()
            print(f"\nPreserved users:")
            for r in remaining:
                print(f"  {r}")

        print("\nReset complete. Schema and admin account preserved.")
    except Exception as e:
        print(f"ERROR: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    run()
