import sys, sqlite3
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
conn = sqlite3.connect("state/registry.sqlite3")
n = conn.execute("SELECT COUNT(*) FROM stage_jobs WHERE stage='fetch' AND status='SUCCEEDED'").fetchone()[0]
snaps = conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
pdfs = conn.execute("SELECT COUNT(*) FROM snapshots WHERE evidence_path LIKE '%.pdf'").fetchone()[0]
print("Succeeded fetch jobs:", n)
print("Snapshots total:", snaps, "| PDFs:", pdfs)
