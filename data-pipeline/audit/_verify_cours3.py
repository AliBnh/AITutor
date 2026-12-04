import sys, json, sqlite3
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

conn = sqlite3.connect("state/registry.sqlite3")
conn.row_factory = sqlite3.Row

manifest = [json.loads(l) for l in
            open("discovery/resource-manifest.jsonl", encoding="utf-8")
            if l.strip()]

# landing-page HTML cached in discovery/evidence, to extract the PDF URL
ev = {}
for jf in Path("discovery/evidence").glob("*.json"):
    m = json.loads(jf.read_text(encoding="utf-8"))
    if m.get("requested_url"):
        ev[m["requested_url"]] = m

missing = []
for r in manifest:
    if r.get("content_category") not in ("course", "mixed_course_exercises"):
        continue
    if r.get("resource_type") != "pdf_document":
        continue
    eid = r["resource_id"].split("-")[-1]
    landing_url = f"https://www.alloschool.com/element/{eid}"
    lm = ev.get(landing_url)
    if not lm:
        continue
    pdf_urls = [u for u in (lm.get("pdf_download_links") or [])
                if ".pdf" in u or u.endswith("/pdf")]
    if not pdf_urls:
        for l in (lm.get("links") or []):
            if "assets/documents" in l["url"] and ".pdf" in l["url"]:
                pdf_urls.append(l["url"])
    if not pdf_urls:
        continue
    pdf_url = pdf_urls[0]
    row = conn.execute("SELECT * FROM snapshots WHERE url = ?", (pdf_url,)).fetchone()
    if row and row["evidence_path"]:
        f = Path(row["evidence_path"])
        if not f.is_absolute():
            f = Path(".") / row["evidence_path"]
        if f.exists():
            continue
    missing.append((r["resource_id"], r["title"][:60], pdf_url[-45:]))

print(f"Cours et exercices corriges: {len(missing)} without confirmed PDF snapshot+file")
for x in missing:
    print("  ", x)

# Also: how many snapshots have NULL resource_id but ARE pdfs? (linkage gap)
n = conn.execute("SELECT COUNT(*) FROM snapshots WHERE evidence_path LIKE '%.pdf' AND resource_id IS NULL").fetchone()[0]
print(f"\nRegistry linkage gap: {n} PDF snapshots with NULL resource_id")
