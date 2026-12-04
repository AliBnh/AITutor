import sys, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

conn_ev = {}
for jf in Path("discovery/evidence").glob("*.json"):
    m = json.loads(jf.read_text(encoding="utf-8"))
    if m.get("requested_url"):
        conn_ev[m["requested_url"]] = m

manifest = [json.loads(l) for l in
            open("discovery/resource-manifest.jsonl", encoding="utf-8")
            if l.strip()]

found = missing_file = missing_ev = 0
missing_list = []
for r in manifest:
    if r.get("content_category") not in ("course", "mixed_course_exercises"):
        continue
    if r.get("resource_type") != "pdf_document":
        continue
    eid = r["resource_id"].split("-")[-1]
    landing = conn_ev.get(f"https://www.alloschool.com/element/{eid}")
    if not landing:
        continue
    pdf_urls = [u for u in (landing.get("pdf_download_links") or [])
                if ".pdf" in u or u.endswith("/pdf")]
    if not pdf_urls:
        for l in (landing.get("links") or []):
            if "assets/documents" in l["url"] and ".pdf" in l["url"]:
                pdf_urls.append(l["url"])
    if not pdf_urls:
        missing_ev += 1
        missing_list.append((r["resource_id"], "no pdf link on landing"))
        continue
    pm = conn_ev.get(pdf_urls[0])
    if pm and pm.get("status") == 200:
        sha = pm.get("sha256", "")
        f = Path("raw/pdf") / sha[:2] / f"{sha}.pdf"
        if f.exists():
            found += 1
        else:
            missing_file += 1
            missing_list.append((r["resource_id"], f"file missing: {pdf_urls[0][-40:]}"))
    else:
        missing_ev += 1
        missing_list.append((r["resource_id"], f"no pdf evidence: {pdf_urls[0][-40:]}"))

print(f"Cours PDFs confirmed on disk: {found}")
print(f"Missing files: {missing_file} | Missing evidence: {missing_ev}")
for x in missing_list[:15]:
    print("  ", x)
