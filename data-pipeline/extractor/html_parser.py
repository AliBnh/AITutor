"""HTML parser: extract slide blocks, text, math, figures from MathML slide pages."""
import hashlib
import sys
from pathlib import Path
from urllib.parse import urljoin

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mathml_converter import convert_mathml_soup

import re
from bs4 import BeautifulSoup, NavigableString


def parse_slide_document(html_bytes: bytes, source_url: str) -> dict:
    """Parse one HTML+MathML slide document into ordered blocks."""
    soup = BeautifulSoup(html_bytes, "html.parser")
    main = soup.select_one(".sld-marker")
    if not main:
        return {"error": "no .sld-marker container", "blocks": []}

    slides = main.select(".slde-content") or main.select(".slide-content, .slide, [class*='slide']")
    blocks = []
    total_mathml = total_ok = 0

    for i, slide in enumerate(slides, 1):
        converted = convert_mathml_soup(slide)
        total_mathml += len(converted)
        total_ok += sum(1 for c in converted if c["success"])

        # plain text without math
        slide_copy = BeautifulSoup(str(slide), "html.parser")
        for m in slide_copy.select("math"):
            m.decompose()
        plain_text = slide_copy.get_text(" ", strip=True)

        ordered_copy = BeautifulSoup(str(slide), "html.parser")
        for element, conversion in zip(ordered_copy.select("math"), converted, strict=True):
            value = conversion["latex"].strip().strip("$").strip()
            replacement = "$" + value + "$" if conversion["success"] else "[formule non extraite]"
            element.replace_with(NavigableString(replacement))
        ordered_text = ordered_copy.get_text(" ", strip=True)

        images = []
        for img in slide.select("img[src]"):
            img_url = urljoin(source_url, img["src"])
            if not img_url.startswith("data:"):
                images.append({"url": img_url, "alt": img.get("alt", ""),
                              "sha256_key": hashlib.sha256(img_url.encode()).hexdigest()[:16]})

        headings = [h.get_text(" ", strip=True) for h in slide.select("h2,h3,h4")]
        text_lower = (plain_text + " ".join(headings)).lower()
        is_exercise = any(w in text_lower for w in
                          ["exercice", "problème", "calculer", "montrer", "démontrer", "déterminer"])
        is_solution = any(w in text_lower for w in
                          ["solution", "corrigé", "correction", "résolution"])

        blocks.append({
            "slide": i, "headings": headings, "plain_text": plain_text,
            "ordered_text": ordered_text, "math": converted, "images": images,
            "is_exercise_slide": is_exercise, "is_solution_slide": is_solution,
        })

    return {"blocks": blocks,
            "stats": {"slides": len(slides), "mathml": total_mathml,
                      "converted": total_ok}}


def parse_landing_page(html_bytes: bytes, source_url: str) -> dict:
    """Extract metadata + PDF links from an element landing page."""
    soup = BeautifulSoup(html_bytes, "html.parser")
    pdf_links = [urljoin(source_url, a["href"]) for a in soup.select("a[href]")
                 if re.search(r"\.pdf(?:$|\?)", a["href"], re.I)
                 or re.search(r"/element/\d+/pdf$", a["href"])]
    embeds = [{"tag": x.name, "src": x.get("src") or x.get("data")}
              for x in soup.select("iframe,embed,object")]
    return {"title": soup.title.get_text(" ", strip=True) if soup.title else None,
            "pdf_links": pdf_links, "embeds": embeds,
            "math_count": len(soup.select("math")),
            "is_mathml_document": len(soup.select("math")) > 10}
