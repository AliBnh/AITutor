"""Seed the registry with all 706 resources from resource-manifest.jsonl."""
import json
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

PIPELINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPELINE / "state"))
from url_registry import Registry

manifest_path = PIPELINE / "discovery" / "resource-manifest.jsonl"
resources = [json.loads(l) for l in manifest_path.read_text(encoding="utf-8").splitlines() if l.strip()]

reg = Registry()
for r in resources:
    reg.upsert_resource(
        resource_id=r["resource_id"],
        source_url=r["source_url"],
        title=r.get("title", ""),
        chapter_ids=r.get("chapter_ids") or [],
        resource_type=r.get("resource_type", "unknown"),
        content_category=r.get("content_category", "unclassified"),
    )
    reg.register_url(r["source_url"], r["resource_id"])
    for url in (r.get("observed_urls") or []):
        reg.register_url(url, r["resource_id"])

count = reg.conn.execute("SELECT COUNT(*) FROM resources").fetchone()[0]
urls = reg.conn.execute("SELECT COUNT(*) FROM urls").fetchone()[0]
print(f"Seeded {count} resources, {urls} URLs into registry.")
reg.close()
