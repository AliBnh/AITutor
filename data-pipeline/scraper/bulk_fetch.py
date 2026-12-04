"""
Bulk fetch driver: downloads all remaining PDFs and slide figures.

Work list:
  1. For each pdf_document resource without a downloaded PDF:
     - if landing page already fetched, extract its PDF link from cached HTML
     - else fetch landing first, then the PDF
  2. All slide figure URLs discovered in cached MathML slide HTML.

Fully resumable: every step goes through the registry; re-runs skip
completed work. 10s crawl delay throughout. Stops after sustained denial.
"""
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPELINE / "scraper"))
sys.path.insert(0, str(PIPELINE / "state"))

from bs4 import BeautifulSoup
from scraper import Scraper
from url_map import load_manifest

EVIDENCE = PIPELINE / "discovery" / "evidence"


def evidence_by_url():
    out = {}
    for jf in EVIDENCE.glob("*.json"):
        try:
            m = json.loads(jf.read_text(encoding="utf-8"))
            if m.get("requested_url"):
                out[m["requested_url"]] = m
        except Exception:
            pass
    return out


def cached_landing_html(resource, ev):
    """Return cached landing HTML bytes if we already fetched it."""
    m = ev.get(resource["source_url"])
    if not m or m.get("status") != 200:
        return None
    key = hashlib.sha256(resource["source_url"].encode()).hexdigest()[:20]
    for p in (EVIDENCE / f"{key}.html",
              PIPELINE / "raw" / "html" / m.get("sha256", "x")[:2] / f"{m['sha256']}.html"):
        if p.exists():
            return p.read_bytes()
    return None


def main():
    import argparse

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--force", action="store_true", help="Refresh eligible cached downloads")
    cli.add_argument("--chapter", type=int, choices=range(1, 16))
    args = cli.parse_args()
    manifest = load_manifest()
    if args.chapter is not None:
        manifest = [item for item in manifest if args.chapter in (item.get("chapter_ids") or [])]
    ev = evidence_by_url()

    # ---------------- Work list 1: PDFs ----------------
    pdf_jobs = []
    for r in manifest:
        if r.get("resource_type") != "pdf_document":
            continue
        rid = r["resource_id"]

        # already downloaded?
        m = ev.get(r["source_url"])
        pdf_url = None
        if m:
            for link in m.get("pdf_download_links") or []:
                if "/assets/documents/" in link:
                    pdf_url = link
                    break
            if not pdf_url:
                for link in m.get("pdf_download_links") or []:
                    if "/element/" in link:
                        pdf_url = link
                        break

        have_pdf = False
        if pdf_url:
            pm = ev.get(pdf_url)
            if pm and pm.get("status") == 200:
                sha = pm.get("sha256")
                if sha and (PIPELINE / "raw" / "pdf" / sha[:2] / f"{sha}.pdf").exists():
                    have_pdf = True

        if have_pdf and not args.force:
            continue
        pdf_jobs.append((r, pdf_url))

    print(f"PDF fetch jobs (landing needed or direct): {len(pdf_jobs)}")

    # ---------------- Work list 2: figures ----------------
    figure_urls = set()
    if args.chapter is None:
        figure_sources = EVIDENCE.glob("*.html")
    else:
        slide_keys = {
            hashlib.sha256(item["source_url"].encode()).hexdigest()[:20]
            for item in manifest if item.get("resource_type") == "html_mathml_document"
        }
        figure_sources = (EVIDENCE / f"{key}.html" for key in sorted(slide_keys))
    for html_file in figure_sources:
        try:
            soup = BeautifulSoup(html_file.read_bytes(), "html.parser")
            for img in soup.select("img[src]"):
                src = img.get("src", "")
                if "/files/premium/maths/tc/" in src or "/files/as-soutien/" in src:
                    if src.startswith("/"):
                        src = "https://www.alloschool.com" + src
                    figure_urls.add(src)
        except Exception:
            pass
    print(f"Figure fetch jobs: {len(figure_urls)}")

    scraper = Scraper(force=args.force)
    stop = False
    results = {"landings": 0, "pdfs": 0, "figures": 0, "errors": [], "skipped_cached": 0}

    # ---- pass 1: landings + PDFs ----
    total = len(pdf_jobs)
    for i, (r, known_pdf_url) in enumerate(pdf_jobs, 1):
        if stop:
            break
        rid = r["resource_id"]
        try:
            if known_pdf_url:
                res = scraper.fetch_url(known_pdf_url, rid)
                if res.get("cached"):
                    results["skipped_cached"] += 1
                elif res.get("status") == 200:
                    results["pdfs"] += 1
                else:
                    results["errors"].append(f"{rid}: pdf {res.get('error')}")
                    if res.get("stop_batch"):
                        stop = True
                print(f"[{i}/{total}] PDF {rid} -> {res.get('status') or res.get('error', '')[:40]}",
                      flush=True)
            else:
                landing = None if args.force else cached_landing_html(r, ev)
                if landing is None:
                    lres = scraper.fetch_url(r["source_url"], rid)
                    results["landings"] += 1
                    if lres.get("stop_batch"):
                        stop = True
                        break
                    if lres.get("status") != 200:
                        results["errors"].append(f"{rid}: landing {lres.get('error')}")
                        continue
                    landing = lres["content"]
                # extract PDF link from the (possibly just-fetched) landing
                from pdf_downloader import extract_pdf_links
                links = extract_pdf_links(landing, r["source_url"])
                assets = [u for u in links if "/assets/documents/" in u]
                if not links:
                    results["errors"].append(f"{rid}: no pdf link on landing")
                    continue
                pdf_url = assets[0] if assets else links[0]
                res = scraper.fetch_url(pdf_url, rid)
                if res.get("cached"):
                    results["skipped_cached"] += 1
                elif res.get("status") == 200:
                    results["pdfs"] += 1
                else:
                    results["errors"].append(f"{rid}: pdf {res.get('error')}")
                    if res.get("stop_batch"):
                        stop = True
                print(f"[{i}/{total}] L+PDF {rid} -> {res.get('status') or res.get('error', '')[:40]}",
                      flush=True)
        except Exception as e:
            results["errors"].append(f"{rid}: exception {str(e)[:120]}")

    # ---- pass 2: figures ----
    if not stop:
        for i, furl in enumerate(sorted(figure_urls), 1):
            if stop:
                break
            res = scraper.fetch_figure(furl)
            if res.get("cached"):
                results["skipped_cached"] += 1
            elif res.get("status") == 200:
                results["figures"] += 1
            else:
                results["errors"].append(f"figure {furl[-40:]}: {res.get('error')}")
                if res.get("stop_batch"):
                    stop = True
            if i % 20 == 0 or i == len(figure_urls):
                print(f"[fig {i}/{len(figure_urls)}] figures_done={results['figures']}",
                      flush=True)

    scraper.close()
    print(json.dumps({k: (v if not isinstance(v, list) else f"{len(v)} items")
                      for k, v in results.items()}, indent=2))
    if results["errors"]:
        (PIPELINE / "state" / "bulk_fetch_errors.json").write_text(
            json.dumps(results["errors"], ensure_ascii=False, indent=2),
            encoding="utf-8")
    print("STOPPED" if stop else "BULK FETCH COMPLETE")
    sys.exit(1 if stop else 0)


if __name__ == "__main__":
    main()
