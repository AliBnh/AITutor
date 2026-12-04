import sqlite3
conn = sqlite3.connect("state/registry.sqlite3")
n = conn.execute("DELETE FROM import_receipts WHERE target_store = 'postgres'").rowcount
conn.commit()
print("Cleared", n, "stale postgres import receipts")
