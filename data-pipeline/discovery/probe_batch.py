"""
Resumable batch prober for Phase 0.0.
Respects robots.txt Crawl-delay (10s).
Caches all responses; re-runs skip cached URLs.
Usage:
  python probe_batch.py elements   -- probe element landing pages
  python probe_batch.py pdfs       -- download PDF files
  python probe_batch.py retry      -- retry errors only
"""
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
BASE = "https://www.alloschool.com"
UA = "AITutorDiscovery/0.1 (educational source inventory; no bulk downloads)"
EVIDENCE = ROOT / "evidence"
RAW_PDF = ROOT / "raw" / "pdf"
RAW_HTML = ROOT / "raw" / "html"
EVIDENCE.mkdir(exist_ok=True)
RAW_PDF.mkdir(parents=True, exist_ok=True)
RAW_HTML.mkdir(parents=True, exist_ok=True)

CRAWL_DELAY = 10  # seconds, from robots.txt


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def cache_key(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:20]


def load_robots() -> RobotFileParser:
    robots_path = EVIDENCE / "robots.txt"
    rp = RobotFileParser()
    rp.parse(robots_path.read_text(encoding="utf-8").splitlines())
    return rp


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = UA
    return s


def probe_url(session: requests.Session, robots: RobotFileParser, url: str, last_request_time: list) -> dict:
    """Fetch a single URL respecting delay, caching, and robots. Returns evidence dict."""
    key = cache_key(url)
    meta_file = EVIDENCE / (key + ".json")
    if meta_file.exists():
        existing = json.loads(meta_file.read_text(encoding="utf-8"))
        # Only skip if it was a success or a non-retriable error (not a connection abort)
        if existing.get("status") and existing["status"] != 429:
            return existing
        if existing.get("error") and "aborted" not in existing.get("error", "").lower() and "RemoteDisconnected" not in existing.get("error", ""):
            return existing

    meta = {"requested_url": url, "checked_at": now_iso(), "redirect_chain": []}

    parsed = urlparse(url)
    if parsed.hostname not in ("www.alloschool.com", "alloschool.com"):
        meta["error"] = f"external_host_not_fetched: {url}"
        meta_file.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        return meta

    if not robots.can_fetch(UA, url):
        meta["error"] = "robots_disallowed"
        meta_file.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        return meta

    # Enforce crawl delay
    elapsed = time.monotonic() - last_request_time[0]
    if elapsed < CRAWL_DELAY:
        time.sleep(CRAWL_DELAY - elapsed)

    try:
        current = url
        for _ in range(8):
            last_request_time[0] = time.monotonic()
            resp = session.get(current, timeout=45, allow_redirects=False)
            meta["redirect_chain"].append({
                "url": current,
                "status": resp.status_code,
                "location": resp.headers.get("Location"),
            })
            if resp.is_redirect:
                loc = resp.headers.get("Location", "")
                new_url = urljoin(current, loc)
                new_parsed = urlparse(new_url)
                if new_parsed.hostname not in ("www.alloschool.com", "alloschool.com"):
                    meta["error"] = f"external_redirect_not_followed: {new_url}"
                    break
                current = new_url
                continue
            break
        else:
            meta["error"] = "redirect_limit_exceeded"
            meta_file.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            return meta

        meta.update({
            "resolved_url": current,
            "status": resp.status_code,
            "content_type": resp.headers.get("Content-Type", ""),
            "bytes": len(resp.content),
            "sha256": hashlib.sha256(resp.content).hexdigest(),
        })

        if resp.status_code == 429:
            retry_after = resp.headers.get("Retry-After", "unknown")
            meta["error"] = f"rate_limited_429 retry_after={retry_after}"
            meta_file.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            print(f"RATE_LIMITED {url}", flush=True)
            return meta

        if resp.status_code != 200:
            meta["error"] = f"http_{resp.status_code}"
            meta_file.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            return meta

        is_pdf = resp.content[:4] == b"%PDF" or "pdf" in resp.headers.get("Content-Type", "").lower()

        if is_pdf:
            # Save to raw/pdf with sha256 key
            sha = meta["sha256"]
            dest = RAW_PDF / f"{sha[:2]}" / f"{sha}.pdf"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(resp.content)
            meta["evidence_file"] = str(dest.relative_to(ROOT))
            # Extract PDF metadata
            try:
                import fitz
                doc = fitz.open(stream=resp.content, filetype="pdf")
                meta["pdf_pages"] = len(doc)
                meta["page_text_chars"] = [len(p.get_text()) for p in doc]
                meta["page_image_counts"] = [len(p.get_images()) for p in doc]
                meta["is_scanned"] = all(c < 50 for c in meta["page_text_chars"])
                txt_path = EVIDENCE / (key + ".txt")
                txt_path.write_text(
                    "\n".join(f"PAGE {i+1}\n{p.get_text()}" for i, p in enumerate(doc)),
                    encoding="utf-8",
                )
            except Exception as e:
                meta["pdf_parse_error"] = str(e)
        else:
            # HTML
            sha = meta["sha256"]
            dest = RAW_HTML / f"{sha[:2]}" / f"{sha}.html"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(resp.content)
            meta["evidence_file"] = str(dest.relative_to(ROOT))
            # Also save to evidence dir for compatibility with analyze_cached
            ev_html = EVIDENCE / (key + ".html")
            ev_html.write_bytes(resp.content)

            soup = BeautifulSoup(resp.content, "html.parser")
            meta["title"] = soup.title.get_text(" ", strip=True) if soup.title else None
            meta["headings"] = [x.get_text(" ", strip=True) for x in soup.select("h1,h2,h3,h4")]
            meta["links"] = [
                {"text": a.get_text(" ", strip=True), "url": urljoin(current, a["href"])}
                for a in soup.select("a[href]")
                if not a["href"].startswith(("#", "javascript:"))
            ]
            meta["embeds"] = [
                {"tag": x.name, "src": x.get("src") or x.get("data")}
                for x in soup.select("iframe,embed,object")
            ]
            meta["math"] = {
                "mathml": len(soup.select("math")),
                "mathjax_scripts": len(soup.select('script[type^="math/"]')),
                "text_latex_delimiters": soup.get_text().count("\\("),
            }
            text = soup.get_text(" ", strip=True)
            meta["text_excerpt"] = text[:1500]
            txt_path = EVIDENCE / (key + ".txt")
            txt_path.write_text(soup.get_text("\n", strip=True), encoding="utf-8")

            # Detect PDF download links
            all_urls = [l["url"] for l in meta["links"]]
            pdf_links = [u for u in all_urls if re.search(r"\.pdf($|\?)", u) or re.search(r"/element/\d+/pdf($|\?)", u)]
            meta["pdf_download_links"] = pdf_links[:5]

            # Detect paywall
            page_text_lower = text.lower()
            meta["paywall_detected"] = any(w in page_text_lower for w in [
                "abonnez-vous", "premium", "connectez-vous pour", "connexion requise",
                "accès réservé", "s'abonner", "veuillez vous connecter"
            ])

    except Exception as e:
        meta["error"] = str(e)

    meta_file.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    status_str = str(meta.get("status", "ERR"))
    extra = meta.get("title") or meta.get("pdf_pages") or meta.get("error", "")[:60]
    print(f"{status_str} {url[:70]} | {extra}", flush=True)
    return meta


def run_probe(url_list: list[dict]):
    resources = [
        json.loads(line) for line in
        (ROOT / "resource-manifest.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    excluded = {
        url
        for resource in resources if resource.get("resource_type") == "premium_video"
        for url in [resource["source_url"], *(resource.get("observed_urls") or [])]
    }
    url_list = [item for item in url_list if item["url"] not in excluded]
    if not url_list:
        return []
    robots = load_robots()
    session = make_session()
    last_t = [0.0]
    results = []
    total = len(url_list)
    for i, item in enumerate(url_list, 1):
        url = item["url"]
        print(f"[{i}/{total}] ", end="", flush=True)
        m = probe_url(session, robots, url, last_t)
        results.append({"input": item, "result": m})
    return results


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "elements"

    if mode == "elements":
        url_list = json.loads((ROOT / "probe-remaining.json").read_text(encoding="utf-8"))
        print(f"Probing {len(url_list)} element landing pages...")
        run_probe(url_list)

    elif mode == "pdfs":
        url_list = json.loads((ROOT / "probe-pdfs.json").read_text(encoding="utf-8"))
        print(f"Downloading {len(url_list)} PDFs...")
        run_probe(url_list)

    elif mode == "retry":
        # Retry all error evidence files
        url_list = []
        for jf in EVIDENCE.glob("*.json"):
            try:
                m = json.loads(jf.read_text(encoding="utf-8"))
                if m.get("error") and not m.get("status"):
                    url_list.append({"url": m["requested_url"], "reason": "retry_error"})
                    jf.unlink()  # remove so probe will re-fetch
            except:
                pass
        print(f"Retrying {len(url_list)} errored URLs...")
        run_probe(url_list)

    else:
        print("Usage: probe_batch.py [elements|pdfs|retry]")
        sys.exit(1)

    print("Done.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
