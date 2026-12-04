"""
Manifest-driven fetcher. HTTP first, Playwright only where verified necessary
(none needed: all discovered content is static HTML/PDF).

Resumable via the SQLite registry: every fetch is a stage job keyed on
(url, content context, fetch version). Unchanged content is skipped.
Crawl-delay enforced; 429/503 trigger exponential backoff; persistent
denial stops the batch.
"""
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "state"))

from robots_checker import RobotsChecker
from rate_limiter import RateLimiter
from pdf_downloader import pdf_destination, save_pdf, decode_php_artifact
from url_registry import Registry, content_sha256

PIPELINE = Path(__file__).resolve().parent.parent
UA = "AlloschoolScraper/1.0 educational-research (+contact@project.ma)"
FETCH_VERSION = "fetch-1.0"
ALLOWED_HOSTS = ("www.alloschool.com", "alloschool.com")


class Scraper:
    def __init__(self, *, force=False):
        self.force = force
        self.robots = RobotsChecker()
        self.limiter = RateLimiter(crawl_delay=self.robots.delay())
        self.registry = Registry()
        self.session = requests.Session()
        self.session.headers["User-Agent"] = UA
        self.consecutive_failures = 0

    # ------------------------------------------------------------------
    def fetch_url(self, url: str, resource_id: str = None) -> dict:
        """
        Fetch one URL with delay, robots check, redirect handling, caching.
        Returns {status, content, sha256, content_type, resolved_url, error}.
        Records the snapshot in the registry. Skips if the exact same
        content was already fetched for this URL (checks via stage job).
        """
        url = decode_php_artifact(url)

        # Stage job: one per (url, fetch version). The input hash is the URL
        # itself; the output is the content hash recorded on completion.
        url_key_src = hashlib.sha256(url.encode()).hexdigest()
        job_key = self.registry.make_job_key(url_key_src, "fetch", FETCH_VERSION)

        prior = self.registry.get_stage_job(job_key)
        if not self.force and prior and prior["status"] == "SUCCEEDED" and prior["output_hash"]:
            # already fetched; find the raw file
            dest = pdf_destination(prior["output_hash"])
            if prior["output_path"]:
                p = PIPELINE / prior["output_path"]
                if p.exists():
                    return {"status": 200, "content": p.read_bytes(),
                            "sha256": prior["output_hash"], "cached": True}
            if dest.exists():
                return {"status": 200, "content": dest.read_bytes(),
                        "sha256": prior["output_hash"], "cached": True}

        if not self.robots.can_fetch(url):
            self.registry.fail_stage_job(job_key, "robots_disallowed", url, terminal=True,
                                         terminal_status="ACCESS_RESTRICTED")
            return {"status": None, "error": "robots_disallowed"}

        host = urlparse(url).hostname
        if host not in ALLOWED_HOSTS:
            self.registry.fail_stage_job(job_key, "external_host", url, terminal=True,
                                         terminal_status="OUT_OF_SCOPE")
            return {"status": None, "error": f"external_host_not_fetched: {url}"}

        if not self.registry.start_stage_job(job_key, resource_id, url_key_src, "fetch",
                                             FETCH_VERSION, force_succeeded=self.force):
            # actively leased or terminal
            prior = self.registry.get_stage_job(job_key)
            return {"status": None, "error": f"job_not_claimable: {prior['status'] if prior else '?'}"}

        try:
            current = url
            for _ in range(8):
                self.limiter.wait()
                if not self.robots.can_fetch(current):
                    self.registry.fail_stage_job(job_key, "robots_disallowed", current,
                                                 terminal=True, terminal_status="ACCESS_RESTRICTED")
                    return {"status": None, "error": "robots_disallowed"}
                resp = self.session.get(current, timeout=45, allow_redirects=False)
                if resp.status_code in (301, 302, 303, 307, 308):
                    loc = resp.headers.get("Location", "")
                    current = urljoin(current, loc)
                    target = urlparse(current)
                    if target.scheme not in ("http", "https") or target.hostname not in ALLOWED_HOSTS:
                        raise ValueError(f"external_redirect: {current}")
                    continue
                break
            else:
                raise ValueError("redirect_limit_exceeded")

            if resp.status_code in (429, 503):
                retry_after = resp.headers.get("Retry-After")
                self.limiter.note_rate_limited(retry_after)
                self.registry.fail_stage_job(job_key, f"HTTP_{resp.status_code}",
                                             f"retry_after={retry_after}")
                self.consecutive_failures += 1
                return {"status": resp.status_code, "error": "rate_limited",
                        "stop_batch": self.consecutive_failures >= 3}

            if resp.status_code != 200:
                self.registry.fail_stage_job(job_key, f"HTTP_{resp.status_code}",
                                             f"non-200 status {resp.status_code}",
                                             terminal=resp.status_code in (403, 404))
                return {"status": resp.status_code, "error": f"http_{resp.status_code}"}

            self.consecutive_failures = 0
            sha = content_sha256(resp.content)
            content_type = resp.headers.get("Content-Type", "")
            is_pdf = resp.content[:4] == b"%PDF" or "pdf" in content_type.lower()

            if is_pdf:
                dest = save_pdf(resp.content, sha)
                rel = str(dest.relative_to(PIPELINE))
            else:
                rel = f"raw/html/{sha[:2]}/{sha}.html"
                dest = PIPELINE / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(resp.content)

            self.registry.record_snapshot(sha, url, resource_id,
                                           len(resp.content), content_type, rel)
            self.registry.complete_stage_job(job_key, output_hash=sha, output_path=rel)
            return {"status": 200, "content": resp.content, "sha256": sha,
                    "content_type": content_type, "resolved_url": current,
                    "is_pdf": is_pdf, "path": rel}

        except Exception as e:
            self.registry.fail_stage_job(job_key, "connection_error", str(e)[:500])
            self.consecutive_failures += 1
            return {"status": None, "error": str(e)[:300]}

    # ------------------------------------------------------------------
    def fetch_landing_then_pdf(self, resource: dict) -> dict:
        """Fetch the element landing page, find its PDF link, download the PDF."""
        rid = resource["resource_id"]
        landing = self.fetch_url(resource["source_url"], rid)
        if landing.get("status") != 200 or landing.get("is_pdf"):
            return {"resource_id": rid, "landing": landing, "pdf": None}

        html = landing["content"]
        from pdf_downloader import extract_pdf_links
        pdf_links = extract_pdf_links(html, landing.get("resolved_url", resource["source_url"]))
        if not pdf_links:
            return {"resource_id": rid, "landing": landing, "pdf": None,
                    "pdf_links_found": 0}

        # prefer assets/documents pattern (text-extractable) over slide-pdf
        assets = [u for u in pdf_links if "/assets/documents/" in u]
        chosen = assets[0] if assets else pdf_links[0]
        pdf = self.fetch_url(chosen, rid)
        return {"resource_id": rid, "landing": landing, "pdf": pdf,
                "pdf_url": chosen}

    # ------------------------------------------------------------------
    def fetch_figure(self, url: str, slide_resource_id: str = None) -> dict:
        """Download a slide figure into raw/assets/sha256/{first2}/{hash}.{ext}."""
        url = decode_php_artifact(url)
        url_key = hashlib.sha256(url.encode()).hexdigest()
        job_key = self.registry.make_job_key(url_key, "fetch", FETCH_VERSION)
        if self.registry.stage_succeeded(job_key):
            return {"status": 200, "cached": True}

        result = self.fetch_url(url, slide_resource_id)
        if result.get("status") == 200:
            # move/copy from raw/html (if mislabeled) into raw/assets
            sha = result["sha256"]
            ext = Path(urlparse(url).path).suffix.lstrip(".").lower() or "img"
            dest = PIPELINE / "raw" / "assets" / sha[:2] / f"{sha}.{ext}"
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                dest.write_bytes(result["content"])
        return result

    def close(self):
        self.registry.close()


if __name__ == "__main__":
    s = Scraper()
    print("Scraper initialized. Crawl-delay:", s.robots.delay())
    s.close()
