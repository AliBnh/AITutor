"""Retry the small set of connection-abort errors from bulk_fetch."""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "state"))

PIPELINE = Path(__file__).resolve().parent.parent
ERRORS_FILE = PIPELINE / "state" / "bulk_fetch_errors.json"

from scraper import Scraper
from url_registry import Registry
from pdf_downloader import extract_pdf_links


def main():
    if not ERRORS_FILE.exists():
        print("No errors file found.")
        return
    errors = json.loads(ERRORS_FILE.read_text(encoding="utf-8"))
    manifest = {r["resource_id"]: r for r in [
        json.loads(l) for l in
        (PIPELINE / "discovery" / "resource-manifest.jsonl").read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]}
    reg = Registry()
    scraper = Scraper()
    resolved = []
    still_failing = []

    for err_str in errors:
        rid = err_str.split(":")[0].strip()
        r = manifest.get(rid)
        if not r:
            still_failing.append(err_str)
            continue
        if r.get("resource_type") == "premium_video":
            print(f"SKIPPED {rid}: premium video")
            continue
        # Clear the failed job so it can be retried
        import hashlib
        url = r["source_url"]
        url_hash = hashlib.sha256(url.encode()).hexdigest()
        job_key = reg.make_job_key(url_hash, "fetch", "fetch-1.0")
        reg.conn.execute("DELETE FROM stage_jobs WHERE job_key = ?", (job_key,))
        reg.conn.commit()
        result = scraper.fetch_landing_then_pdf(r)
        if result.get("pdf") and result["pdf"].get("status") == 200:
            resolved.append(rid)
            print(f"RESOLVED {rid}")
        elif result.get("landing") and result["landing"].get("status") == 200:
            resolved.append(rid)
            print(f"LANDING OK {rid}")
        else:
            still_failing.append(err_str)
            print(f"STILL FAILING {rid}: {result}")

    scraper.close()
    print(f"Resolved: {len(resolved)}, still failing: {len(still_failing)}")
    if still_failing:
        ERRORS_FILE.write_text(json.dumps(still_failing, ensure_ascii=False, indent=2),
                               encoding="utf-8")

if __name__ == "__main__":
    main()
