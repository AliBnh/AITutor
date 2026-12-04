import sys, json, sqlite3
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from collections import defaultdict

conn = sqlite3.connect("state/registry.sqlite3")
conn.row_factory = sqlite3.Row

rows = conn.execute("""
    SELECT r.resource_id, r.title, r.content_category, r.resource_type, s.evidence_path
    FROM resources r
    LEFT JOIN snapshots s ON s.resource_id = r.resource_id AND s.evidence_path LIKE '%.pdf'
    WHERE r.resource_type IN ('pdf_document','html_mathml_document')
""").fetchall()

manifest = {}
for l in open("discovery/resource-manifest.jsonl", encoding="utf-8"):
    if l.strip():
        r = json.loads(l)
        manifest[r["resource_id"]] = r

by_ch = defaultdict(lambda: defaultdict(list))
for row in rows:
    rid = row["resource_id"]
    m = manifest.get(rid, {})
    cids = m.get("chapter_ids") or ["cross"]
    cat = row["content_category"] or "other"
    key = ("cours" if cat in ("course", "mixed_course_exercises") else
           "summary" if cat == "summary" else
           "corrected" if cat in ("corrected_exercises", "series_correction") else
           "uncorrected" if cat == "uncorrected_exercises" else
           "devoir" if cat in ("test_paper", "test_correction") else "other")
    for cid in cids:
        by_ch[cid][key].append((rid, row["title"][:60], row["evidence_path"] is not None))

print(f"{'ch':5s} {'cours':>12s} {'summary':>12s} {'corrected':>12s} {'uncorrected':>12s}")
total_missing = []
for cid in list(range(1, 16)) + ["cross"]:
    c = by_ch[cid]
    n_cours, pdf_cours = len(c["cours"]), sum(1 for x in c["cours"] if x[2])
    print(f"{str(cid):5s} {n_cours:3d} (pdf {pdf_cours:3d}) {len(c['summary']):6d}      "
          f"{len(c['corrected']):6d}        {len(c['uncorrected']):6d}")
    for rid, title, has in c["cours"]:
        if not has:
            total_missing.append((cid, rid, title))

print()
print("Cours resources WITHOUT a downloaded PDF:", len(total_missing))
for x in total_missing[:10]:
    print("  ", x)
