"""
Phase 0.0 MathML-to-LaTeX extraction proof.
Runs entirely offline on cached HTML evidence files.
Produces:
  - samples/{element_id}/blocks.json  for every HTML+MathML slide (all 14)
  - mathml_extraction_report.json     per-element and per-tag conversion stats
"""
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
SAMPLES = ROOT / "samples"
SAMPLES.mkdir(exist_ok=True)


# ---------------------------------------------------------------------------
# MathML -> LaTeX converter (structural, no external deps beyond stdlib + bs4)
# ---------------------------------------------------------------------------

def mathml_to_latex(node) -> tuple[str, list[str]]:
    """
    Convert a MathML <math> element to LaTeX.
    Returns (latex_string, list_of_warnings).
    Handles: mi, mn, mo, mrow, msup, msub, msubsup, mfrac, msqrt, mroot,
             mfenced, menclose, mspace, mtable/mtr/mtd, mtext, mover, munder.
    Tags not handled are recorded in warnings.
    """
    warnings = []
    unhandled = set()

    def convert(node) -> str:
        if isinstance(node, str):
            return node.strip()
        if not isinstance(node, Tag):
            return ""
        tag = node.name.lower() if node.name else ""

        children = [c for c in node.children if str(c).strip()]

        def kids():
            return [convert(c) for c in children]

        if tag == "math":
            inner = " ".join(kids())
            display = node.get("display", "")
            if display == "block":
                return f"\\[ {inner} \\]"
            return f"${inner}$"

        elif tag == "mrow":
            return " ".join(kids())

        elif tag == "mi":
            t = node.get_text(strip=True)
            # common special identifiers
            specials = {"π": r"\pi", "∞": r"\infty", "ℝ": r"\mathbb{R}",
                        "ℚ": r"\mathbb{Q}", "ℤ": r"\mathbb{Z}", "ℕ": r"\mathbb{N}",
                        "𝔻": r"\mathbb{D}", "α": r"\alpha", "β": r"\beta",
                        "γ": r"\gamma", "θ": r"\theta", "φ": r"\phi",
                        "ε": r"\varepsilon", "δ": r"\delta", "λ": r"\lambda"}
            return specials.get(t, t)

        elif tag == "mn":
            return node.get_text(strip=True)

        elif tag == "mo":
            t = node.get_text(strip=True)
            op_map = {
                "×": r"\times", "÷": r"\div", "±": r"\pm", "≤": r"\leq",
                "≥": r"\geq", "≠": r"\neq", "≈": r"\approx", "→": r"\to",
                "⟹": r"\Rightarrow", "⇔": r"\Leftrightarrow", "∈": r"\in",
                "∉": r"\notin", "⊂": r"\subset", "∪": r"\cup", "∩": r"\cap",
                "∧": r"\wedge", "∨": r"\vee", "¬": r"\neg", "∀": r"\forall",
                "∃": r"\exists", "∑": r"\sum", "∏": r"\prod", "∫": r"\int",
                "√": r"\sqrt", "|": r"|", "‖": r"\|", "·": r"\cdot",
            }
            return op_map.get(t, t)

        elif tag == "msup":
            k = kids()
            if len(k) >= 2:
                return f"{{{k[0]}}}^{{{k[1]}}}"
            return " ".join(k)

        elif tag == "msub":
            k = kids()
            if len(k) >= 2:
                return f"{{{k[0]}}}_{{{k[1]}}}"
            return " ".join(k)

        elif tag == "msubsup":
            k = kids()
            if len(k) >= 3:
                return f"{{{k[0]}}}_{{{k[1]}}}^{{{k[2]}}}"
            return " ".join(k)

        elif tag == "mfrac":
            k = kids()
            if len(k) >= 2:
                return rf"\frac{{{k[0]}}}{{{k[1]}}}"
            return " ".join(k)

        elif tag == "msqrt":
            inner = " ".join(kids())
            return rf"\sqrt{{{inner}}}"

        elif tag == "mroot":
            k = kids()
            if len(k) >= 2:
                return rf"\sqrt[{k[1]}]{{{k[0]}}}"
            return rf"\sqrt{{{' '.join(k)}}}"

        elif tag == "mfenced":
            opens = node.get("open", "(")
            closes = node.get("close", ")")
            sep = node.get("separators", ",")
            k = kids()
            # map bracket types
            bracket_map = {
                "(": (r"\left(", r"\right)"),
                "[": (r"\left[", r"\right]"),
                "{": (r"\left\{", r"\right\}"),
                "|": (r"\left|", r"\right|"),
                "‖": (r"\left\|", r"\right\|"),
                "": ("", ""),
            }
            lbr, rbr = bracket_map.get(opens, (opens, closes))
            inner = f" {sep} ".join(k)
            return f"{lbr} {inner} {rbr}"

        elif tag == "menclose":
            notation = node.get("notation", "")
            inner = " ".join(kids())
            if "radical" in notation:
                return rf"\sqrt{{{inner}}}"
            elif "box" in notation:
                return rf"\boxed{{{inner}}}"
            elif "circle" in notation:
                return rf"\encircle{{{inner}}}"  # not standard; flag
            elif "updiagonalstrike" in notation or "downdiagonalstrike" in notation:
                return rf"\cancel{{{inner}}}"
            else:
                warnings.append(f"menclose notation={notation!r} not fully handled")
                return inner

        elif tag == "mspace":
            width = node.get("width", "")
            if width:
                return r"\;"
            return " "

        elif tag == "mtext":
            t = node.get_text(strip=True)
            if t:
                return rf"\text{{{t}}}"
            return ""

        elif tag == "mover":
            k = kids()
            if len(k) >= 2:
                accent_map = {"→": r"\vec", "⃗": r"\vec", "→": r"\vec",
                               "^": r"\hat", "~": r"\tilde", "‾": r"\overline",
                               "¯": r"\overline", "˙": r"\dot", "⃛": r"\ddot"}
                acc = accent_map.get(k[1], None)
                if acc:
                    return rf"{acc}{{{k[0]}}}"
                return rf"\overset{{{k[1]}}}{{{k[0]}}}"
            return " ".join(k)

        elif tag == "munder":
            k = kids()
            if len(k) >= 2:
                return rf"\underset{{{k[1]}}}{{{k[0]}}}"
            return " ".join(k)

        elif tag == "mtable":
            rows = []
            for tr in node.select("mtr"):
                cells = [convert(td) for td in tr.select("mtd")]
                rows.append(" & ".join(cells))
            inner = r" \\ ".join(rows)
            return rf"\begin{{array}}{{{'c' * max(len(r.split('&')) for r in rows) if rows else 1}}}{inner}\end{{array}}"

        elif tag in ("mtr", "mtd"):
            return " ".join(kids())

        elif tag == "mstyle":
            return " ".join(kids())

        elif tag == "merror":
            warnings.append(f"merror in MathML: {node.get_text(strip=True)!r}")
            return rf"\text{{ERROR}}"

        elif tag == "mpadded":
            return " ".join(kids())

        elif tag == "semantics":
            # take first child (the MathML presentation)
            for c in node.children:
                if isinstance(c, Tag):
                    return convert(c)
            return ""

        elif tag == "annotation":
            return ""  # skip annotation children

        else:
            unhandled.add(tag)
            return " ".join(kids())

    result = convert(node)
    if unhandled:
        warnings.append(f"unhandled_tags: {sorted(unhandled)}")
    return result, warnings


# ---------------------------------------------------------------------------
# Process a single HTML file
# ---------------------------------------------------------------------------

def process_slide_html(html_bytes: bytes, source_url: str, element_id: str) -> dict:
    """
    Extract all slides from an HTML+MathML document.
    Returns a dict with:
      - blocks: list of per-slide block dicts
      - stats: conversion statistics
    """
    soup = BeautifulSoup(html_bytes, "html.parser")
    main = soup.select_one(".sld-marker")
    if not main:
        return {"error": "no .sld-marker container found", "blocks": [], "stats": {}}

    slides = main.select(".slde-content")
    if not slides:
        # fallback: try other slide containers
        slides = main.select(".slide-content, .slide, [class*='slide']")

    blocks = []
    total_mathml = 0
    total_converted = 0
    total_warnings = 0
    unhandled_tags_global = set()

    for i, slide in enumerate(slides, 1):
        mathml_elements = slide.select("math")
        total_mathml += len(mathml_elements)

        converted_math = []
        slide_warnings = []
        for math_el in mathml_elements:
            latex, warns = mathml_to_latex(math_el)
            converted_math.append({
                "original_mathml": str(math_el)[:500],
                "latex": latex,
                "warnings": warns,
                "success": bool(latex and latex != "$  $"),
            })
            if warns:
                slide_warnings.extend(warns)
                for w in warns:
                    if "unhandled_tags:" in w:
                        tags = w.replace("unhandled_tags:", "").strip().strip("[]").replace("'", "").split(", ")
                        unhandled_tags_global.update(tags)

        converted_ok = sum(1 for c in converted_math if c["success"])
        total_converted += converted_ok
        total_warnings += len(slide_warnings)

        # Extract plain text (non-math)
        slide_copy = BeautifulSoup(str(slide), "html.parser")
        for m in slide_copy.select("math"):
            m.decompose()
        plain_text = slide_copy.get_text(" ", strip=True)

        # Images
        images = []
        for img in slide.select("img[src]"):
            img_url = urljoin(source_url, img["src"])
            if not img_url.startswith("data:"):
                images.append({
                    "url": img_url,
                    "alt": img.get("alt", ""),
                    "sha256_key": hashlib.sha256(img_url.encode()).hexdigest()[:16],
                })

        # Section heading
        headings = [h.get_text(" ", strip=True) for h in slide.select("h2,h3,h4")]

        # Detect if this slide contains exercises vs course content
        slide_text_lower = (plain_text + " ".join(headings)).lower()
        is_exercise = any(w in slide_text_lower for w in ["exercice", "problème", "calculer", "montrer", "démontrer", "déterminer"])
        is_solution = any(w in slide_text_lower for w in ["solution", "corrigé", "correction", "résolution"])

        blocks.append({
            "slide": i,
            "headings": headings,
            "plain_text": plain_text[:800],
            "mathml_count": len(mathml_elements),
            "converted_math": converted_math,
            "conversion_rate": f"{converted_ok}/{len(mathml_elements)}" if mathml_elements else "0/0",
            "images": images,
            "is_exercise_slide": is_exercise,
            "is_solution_slide": is_solution,
            "slide_warnings": slide_warnings[:10],
            "source_html_length": len(str(slide)),
            "validation_status": "mathml_converted" if converted_math else "no_math_in_slide",
        })

    stats = {
        "total_slides": len(slides),
        "total_mathml_elements": total_mathml,
        "total_converted_ok": total_converted,
        "conversion_rate_pct": round(100 * total_converted / total_mathml, 1) if total_mathml else None,
        "total_warnings": total_warnings,
        "unhandled_tags": sorted(unhandled_tags_global),
        "has_exercises": any(b["is_exercise_slide"] for b in blocks),
        "has_solutions": any(b["is_solution_slide"] for b in blocks),
        "outline": [h for b in blocks for h in b["headings"]],
    }

    return {"blocks": blocks, "stats": stats}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    # Find all evidence HTML files that have MathML (from the meta JSONs)
    slide_elements = []
    for jf in sorted(EVIDENCE.glob("*.json")):
        try:
            m = json.loads(jf.read_text(encoding="utf-8"))
        except Exception:
            continue
        if m.get("status") != 200:
            continue
        url = m.get("requested_url", "")
        if "/element/" not in url:
            continue
        math_count = (m.get("math") or {}).get("mathml", 0)
        if math_count < 10:
            continue

        # Find the corresponding HTML file
        key = jf.stem
        html_path = EVIDENCE / (key + ".html")
        if not html_path.exists():
            # Try raw/html
            sha = m.get("sha256", "")
            if sha:
                html_path = ROOT / "raw" / "html" / sha[:2] / f"{sha}.html"
        if not html_path.exists():
            print(f"  MISSING HTML for {url}")
            continue

        import re as _re
        eid_m = _re.search(r"/element/(\d+)", url)
        eid = eid_m.group(1) if eid_m else key

        slide_elements.append({
            "element_id": eid,
            "source_url": url,
            "html_path": html_path,
            "mathml_count": math_count,
            "meta": m,
        })

    print(f"Found {len(slide_elements)} HTML+MathML slide documents to process")

    all_reports = []

    for item in slide_elements:
        eid = item["element_id"]
        url = item["source_url"]
        html_bytes = item["html_path"].read_bytes()
        print(f"\nProcessing element/{eid} ({item['mathml_count']} MathML)...")

        result = process_slide_html(html_bytes, url, eid)

        # Save blocks.json
        out_dir = SAMPLES / eid
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "blocks.json").write_text(
            json.dumps(result["blocks"], ensure_ascii=False, indent=2), encoding="utf-8"
        )

        # Print stats
        stats = result.get("stats", {})
        print(f"  Slides: {stats.get('total_slides')} | MathML: {stats.get('total_mathml_elements')} | "
              f"Converted: {stats.get('total_converted_ok')} ({stats.get('conversion_rate_pct')}%) | "
              f"Warnings: {stats.get('total_warnings')} | "
              f"Unhandled: {stats.get('unhandled_tags')}")

        all_reports.append({
            "element_id": eid,
            "source_url": url,
            "stats": stats,
            "sample_conversions": [
                {
                    "slide": b["slide"],
                    "heading": b["headings"][:1],
                    "first_math": b["converted_math"][0] if b["converted_math"] else None,
                }
                for b in result["blocks"]
                if b.get("converted_math")
            ][:3],
        })

    # Save global report
    report_path = ROOT / "mathml_extraction_report.json"
    report_path.write_text(json.dumps(all_reports, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved mathml_extraction_report.json with {len(all_reports)} elements")

    # Summary
    total_math = sum(r["stats"].get("total_mathml_elements", 0) for r in all_reports)
    total_ok = sum(r["stats"].get("total_converted_ok", 0) for r in all_reports)
    all_unhandled = set()
    for r in all_reports:
        all_unhandled.update(r["stats"].get("unhandled_tags", []))
    print(f"\nGlobal conversion: {total_ok}/{total_math} ({round(100*total_ok/total_math,1) if total_math else 0}%)")
    print(f"Unhandled tags across all docs: {sorted(all_unhandled)}")


if __name__ == "__main__":
    main()
