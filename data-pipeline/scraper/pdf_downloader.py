"""Downloads PDFs -> stores under raw/pdf/sha256/{first2}/{hash}.pdf (content-hash keys)."""
import hashlib
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent.parent
RAW_PDF = PIPELINE / "raw" / "pdf"


def pdf_destination(sha256: str) -> Path:
    dest = RAW_PDF / sha256[:2] / f"{sha256}.pdf"
    dest.parent.mkdir(parents=True, exist_ok=True)
    return dest


def extract_pdf_links(html_bytes: bytes, base_url: str) -> list:
    """All direct PDF links on a landing page (both URL patterns)."""
    from bs4 import BeautifulSoup
    from urllib.parse import urljoin

    soup = BeautifulSoup(html_bytes, "html.parser")
    links = []
    for a in soup.select("a[href]"):
        href = urljoin(base_url, a["href"])
        # Pattern A: assets/documents/....pdf  (also the index.ph%70 variant)
        # Pattern B: /element/{id}/pdf
        if re.search(r"\.pdf(?:$|\?)", href, re.I) or re.search(r"/element/\d+/pdf$", href):
            links.append(href)
    return links


def decode_php_artifact(url: str) -> str:
    """Decode the index.ph%70 URL-encoding artifact (ph%70 = php)."""
    return url.replace("index.ph%70", "index.php")


def save_pdf(content: bytes, sha256: str = None) -> Path:
    if sha256 is None:
        sha256 = hashlib.sha256(content).hexdigest()
    dest = pdf_destination(sha256)
    if not dest.exists():
        dest.write_bytes(content)
    return dest
