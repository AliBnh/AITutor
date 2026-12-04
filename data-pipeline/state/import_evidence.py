"""
Import Phase 0.0 evidence (53 evidence JSONs + 46 PDFs) into the registry
as completed fetch stage jobs, so the bulk fetcher skips them.
"""
import hashlib
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPELINE / "state"))
from url_registry import Registry

EVIDENCE = PIPELINE / "discovery" / "evidence"
FETCH_VERSION = "fetch-1.0"

reg = Registry()
imported = skipped = 0

for jf in sorted(EVIDENCE.glob("*.json")):
    try:
        m = json.loads(jf.read_text(encoding="utf-8"))
    except Exception:
        continue
    url = m.get("requested_url")
    sha = m.get("sha256")
    if not url or not sha or m.get("status") != 200:
        continue

    # locate the raw bytes
    candidates = []
    ev_file = m.get("evidence_file")
    if ev_file:
        p = Path(ev_file)
        candidates.append(PIPELINE / p if not p.is_absolute() else p)
    key = hashlib.sha256(url.encode()).hexdigest()[:20]
    candidates.extend([
        EVIDENCE / f"{key}.html",
        EVIDENCE / f"{key}.pdf",
        PIPELINE / "raw" / "html" / sha[:2] / f"{sha}.html",
        PIPELINE / "raw" / "pdf" / sha[:2] / f"{sha}.pdf",
    ])
    src = next((c for c in candidates if c.exists()), None)
    if not src:
        skipped += 1
        continue

    # ensure canonical raw location exists
    if src.suffix.lower() == ".pdf":
        rel = f"raw/pdf/{sha[:2]}/{sha}.pdf"
    else:
        rel = f"raw/html/{sha[:2]}/{sha}.html"
    dest = PIPELINE / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        dest.write_bytes(src.read_bytes())

    # also make sure the discovery/evidence copy exists for the analysis scripts
    url_key = hashlib.sha256(url.encode()).hexdigest()[:20]
    for ext in (".html", ".pdf"):
        if src.suffix.lower() == ext[1:]:
            if not (EVIDENCE / f"{url_key}{ext}").exists() and dest.exists():
                (EVIDENCE / f"{url_key}{ext}").write_bytes(dest.read_bytes())

    resource_id = None
    row = reg.conn.execute(
        "SELECT resource_id FROM urls WHERE url = ?", (url,)
    ).fetchone()
    if row and row["resource_id"]:
        resource_id = row["resource_id"]
    else:
        rid = "alloschool-element-" + url.rstrip("/").rsplit("/", 1)[-1]
        if reg.get_resource(rid):
            resource_id = rid

    url_hash = hashlib.sha256(url.encode()).hexdigest()
    job_key = reg.make_job_key(url_hash, "fetch", FETCH_VERSION)
    if reg.stage_succeeded(job_key):
        continue
    if not reg.get_stage_job(job_key):
        reg.conn.execute(
            """INSERT INTO stage_jobs
               (job_key, resource_id, source_hash, stage, stage_version, status,
                attempt_count, max_attempts, created_at, started_at, completed_at,
                output_hash, output_path)
               VALUES (?, ?, ?, 'fetch', ?, 'SUCCEEDED', 1, 3, ?, ?, ?, ?, ?)""",
            (job_key, resource_id, url_hash, FETCH_VERSION,
             m.get("checked_at", ""), m.get("checked_at", ""),
             m.get("checked_at", ""), sha, rel),
        )
    reg.record_snapshot(sha, url, resource_id,
                        m.get("bytes", 0), m.get("content_type", ""), rel)
    imported += 1

reg.conn.commit()
n = reg.conn.execute(
    "SELECT COUNT(*) FROM stage_jobs WHERE stage='fetch' AND status='SUCCEEDED'"
).fetchone()[0]
snaps = reg.conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
print(f"Imported {imported} fetch jobs ({skipped} skipped, no bytes found).")
print(f"Registry now has {n} succeeded fetch jobs, {snaps} snapshots.")
reg.close()
