"""
Fix registry linkage: PDF snapshots with NULL resource_id get linked to
their parent resource via the landing-page evidence chain (landing URL ->
PDF URL -> snapshot). Also records the decoded-URL aliases.
"""
import hashlib
import json
import sys
from pathlib import Path
import sqlite3

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent.parent
conn = sqlite3.connect(str(PIPELINE / "state" / "registry.sqlite3"))
conn.row_factory = sqlite3.Row

manifest = [json.loads(l) for l in
            (PIPELINE / "discovery" / "resource-manifest.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]

ev = {}
for jf in (PIPELINE / "discovery" / "evidence").glob("*.json"):
    m = json.loads(jf.read_text(encoding="utf-8"))
    if m.get("requested_url"):
        ev[m["requested_url"]] = m

linked = 0
files_ok = 0
still_missing = []

for r in manifest:
    if r.get("resource_type") != "pdf_document":
        continue
    rid = r["resource_id"]
    # already linked?
    existing = conn.execute(
        "SELECT 1 FROM snapshots WHERE resource_id = ? AND evidence_path LIKE '%.pdf'",
        (rid,)).fetchone()
    if existing:
        files_ok += 1
        continue
    eid = rid.split("-")[-1]
    landing = ev.get(f"https://www.alloschool.com/element/{eid}")
    if not landing:
        continue
    pdf_urls = [u for u in (landing.get("pdf_download_links") or [])
                if ".pdf" in u or u.endswith("/pdf")]
    if not pdf_urls:
        for l in (landing.get("links") or []):
            if "assets/documents" in l["url"] and ".pdf" in l["url"]:
                pdf_urls.append(l["url"])
    if not pdf_urls:
        continue
    raw_url = pdf_urls[0]
    decoded = raw_url.replace("index.ph%70", "index.php")
    for url in (raw_url, decoded):
        row = conn.execute("SELECT * FROM snapshots WHERE url = ?", (url,)).fetchone()
        if row:
            f = PIPELINE / row["evidence_path"]
            if f.exists():
                conn.execute("UPDATE snapshots SET resource_id = ? WHERE url = ?",
                             (rid, url))
                conn.execute("""UPDATE stage_jobs SET resource_id = ?
                                WHERE job_key IN (SELECT job_key FROM stage_jobs
                                WHERE source_hash = ?)""",
                             (rid, hashlib.sha256(url.encode()).hexdigest()))
                linked += 1
                files_ok += 1
                break
    else:
        still_missing.append((rid, decoded[-50:]))

conn.commit()

# recount
n_linked = conn.execute(
    "SELECT COUNT(DISTINCT resource_id) FROM snapshots WHERE evidence_path LIKE '%.pdf' AND resource_id IS NOT NULL"
).fetchone()[0]
n_null = conn.execute(
    "SELECT COUNT(*) FROM snapshots WHERE evidence_path LIKE '%.pdf' AND resource_id IS NULL"
).fetchone()[0]
print(f"Newly linked: {linked}")
print(f"PDF resources with linked snapshot: {n_linked}")
print(f"PDF snapshots still NULL (orphan/shared files): {n_null}")
print(f"Resources still missing a PDF: {len(still_missing)}")
for x in still_missing:
    print("  ", x)
