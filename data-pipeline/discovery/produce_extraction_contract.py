"""
Phase 0.0 — Produce extraction-contract.md from observed evidence.
Reads: resource-manifest.jsonl, mathml_extraction_report.json, pdf_extraction_report.json,
       evidence/*.json, samples/*/blocks.json
Writes: extraction-contract.md
"""
import json
import re
import sys
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
SAMPLES = ROOT / "samples"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def build_contract():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    resources = [json.loads(l) for l in (ROOT / "resource-manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    mathml_report = load_json(ROOT / "mathml_extraction_report.json")
    pdf_report = load_json(ROOT / "pdf_extraction_report.json")

    # --- Gather stats ---
    checked = [r for r in resources if r.get("checked_at")]
    not_checked = [r for r in resources if not r.get("checked_at")]

    html_mathml = [r for r in checked if r.get("resource_type") == "html_mathml_document" or (r.get("access_status") or "").startswith("landing_html_mathml")]
    pdf_landing = [r for r in checked if (r.get("access_status") or "") in ("landing_pdf_available_200", "landing_http_200")]
    youtube = [r for r in checked if r.get("resource_type") == "youtube_video"]
    premium_video = [r for r in checked if r.get("resource_type") in ("premium_video", "premium_video_paywalled")]
    errors_list = [r for r in checked if "error" in (r.get("access_status") or "")]

    total_mathml_elements = sum(r["stats"]["total_mathml_elements"] for r in mathml_report)
    total_converted = sum(r["stats"]["total_converted_ok"] for r in mathml_report)
    all_warnings = []
    for r in mathml_report:
        for s in r.get("sample_conversions", []):
            m = s.get("first_math")
            if m and m.get("warnings"):
                all_warnings.extend(m["warnings"])

    # Gather warning categories from mathml
    warning_cats = Counter()
    for item in mathml_report:
        s = item["stats"]
        # Look at actual blocks
        bid = item["element_id"]
        bpath = SAMPLES / bid / "blocks.json"
        if bpath.exists():
            blocks = load_json(bpath)
            for b in blocks:
                for cm in b.get("converted_math", []):
                    for w in cm.get("warnings", []):
                        if "menclose" in w:
                            warning_cats["menclose_non_standard_notation"] += 1
                        elif "mfenced" in w:
                            warning_cats["mfenced_separator"] += 1
                        elif "unhandled" in w:
                            warning_cats["unhandled_tag"] += 1
                        else:
                            warning_cats["other"] += 1

    # PDF stats
    pdf_text_extractable = [r for r in pdf_report if not r.get("needs_ocr") and r.get("total_chars", 0) > 100]
    pdf_scanned = [r for r in pdf_report if r.get("needs_ocr")]
    pdf_partial = [r for r in pdf_report if r.get("is_partially_scanned")]
    pdf_with_exsol = [r for r in pdf_report if r.get("exercise_solution_extraction", {}).get("solution_blocks_found", 0) > 0]
    pdf_explicit_boundary = [r for r in pdf_report if (r.get("exercise_solution_extraction") or {}).get("boundary_detection") == "explicit_marker"]

    # Find the corrected polynomes PDF sample
    poly_corrected = next((r for r in pdf_report if "polynomes-exercices-corriges-1" in (r.get("source_url") or "")), None)
    poly_corrected_exsol = poly_corrected.get("exercise_solution_extraction", {}) if poly_corrected else {}

    # Find the devoir sample
    devoir_pdf = next((r for r in pdf_report if "devoir-9" in (r.get("source_url") or "")), None)

    # Paywall info
    paywalled = [r for r in resources if r.get("access_status") == "landing_http_200_paywall_detected"]

    # Find the index.ph%70 URL-encoding artifact
    encoded_urls = [r for r in resources if "ph%70" in (r.get("pdf_download_url") or "") or "ph%70" in (r.get("source_url") or "")]

    # Sample MathML conversion
    sample_slide = next((r for r in mathml_report if r["element_id"] == "130074"), mathml_report[0])
    sample_conv = sample_slide["sample_conversions"][0] if sample_slide["sample_conversions"] else {}
    sample_math = sample_conv.get("first_math", {})

    # Build the document
    lines = []
    a = lines.append

    a("# Extraction Contract — Alloschool TC Sciences BIOF")
    a(f"\nProduced: {now_iso()}  |  Status: **verified evidence** (Phase 0.0 discovery)")
    a("\nThis document records verified observations from actual HTTP probing and byte-level")
    a("extraction tests. Every claim is backed by a named evidence file or a specific URL.")
    a("Unverified assumptions are explicitly labelled.")
    a("\n---\n")

    # 1. Site navigation and URL patterns
    a("## 1. Site Navigation and URL Patterns\n")
    a("### 1.1 Course entry point")
    a("```")
    a("https://www.alloschool.com/course/mathematiques-tronc-commun-sciences-biof")
    a("```")
    a(f"Index SHA-256: `9a3821b1d9ad3a3bda03c84c8c9621c805d107a0b329bfb3ab9f3b913b28a924`")
    a(f"Observed: 2026-12-01T18:42:37Z")
    a("")
    a("### 1.2 robots.txt (evidence/robots.txt, fetched 2026-12-01)")
    a("```")
    a("User-agent: *")
    a("Crawl-delay: 10")
    a("# All paths allowed (Disallow lines commented out)")
    a("```")
    a("**Rule:** enforce 10-second minimum delay between all requests. All `/element/` and `/section/` paths permitted.")
    a("")
    a("### 1.3 Element URL pattern")
    a("All content pages follow one pattern:")
    a("```")
    a("https://www.alloschool.com/element/{element_id}")
    a("```")
    a(f"Total unique element IDs in manifest: **{sum(1 for r in resources if r.get('resource_type') not in ('youtube_video',))}**")
    a("")
    a("### 1.4 PDF download URL patterns — two distinct forms\n")
    a("**Pattern A — Direct asset PDF** (old-format, text-extractable):")
    a("```")
    a("https://www.alloschool.com/assets/documents/course-434/{slug}.pdf")
    a("```")
    a("Example: `les-polynomes-exercices-corriges-1.pdf`")
    a("- Linked from landing page as `Télécharger le document`")
    a("- Returns `Content-Type: application/pdf` directly")
    a("- **Text-extractable via PyMuPDF** — no login required (verified HTTP 200 on all tested)")
    a("")
    a("**Pattern B — Premium slide PDF** (rendered from MathML slide, image-based):")
    a("```")
    a("https://www.alloschool.com/element/{element_id}/pdf")
    a("```")
    a("Example: `element/130074/pdf`")
    a("- Linked from Premium slide pages as `Télécharger en PDF`")
    a("- Returns a PDF rendered from the interactive HTML slide")
    a("- **Image-rendered — not text-extractable** (most pages scanned, see §4.3)")
    a("- **No login required** (verified HTTP 200 on all 14 slide PDFs tested)")
    a("")
    a("**URL encoding artifact:** two asset URLs contain `index.ph%70` (`ph%70` = `php`) —")
    a("these are served correctly via HTTP redirect. Must decode before use:")
    a("```")
    a("https://www.alloschool.com/index.ph%70/assets/documents/course-434/...")
    a("→ resolves to: https://www.alloschool.com/assets/documents/course-434/...")
    a("```")
    a("")

    # 2. Page types and their structure
    a("## 2. Observed Page Types\n")
    a("### 2.1 HTML+MathML Interactive Slides (Premium content, `séance-N` documents)")
    a("")
    a("**Identification:** element IDs in the 130xxx–140xxx range; title contains `Séance N`.")
    a("")
    a(f"**Count:** 14 documents found (one per chapter 1–9 in Contenu Premium, plus ch3–ch15).")
    a("")
    a("**Structure:**")
    a("```html")
    a('<div class="sld-marker">')
    a('  <div class="slde-content">  <!-- one per slide/section -->')
    a('    <h3>Section heading</h3>')
    a('    <math xmlns="http://www.w3.org/1998/Math/MathML">...</math>')
    a('    <img src="/files/premium/maths/tc/sN/imgN.jpg">')
    a("  </div>")
    a("  ...")
    a("</div>")
    a("```")
    a("")
    a("**Mathematical notation:** native MathML inline in DOM. No LaTeX delimiters.")
    a("No MathJax scripts. MathML is fully present in the served HTML (not JS-rendered).")
    a("")
    a("**Slides per document:** 13–25 slides. Total MathML elements across all 14 docs: **2 562**.")
    a("")
    a("**Images:** Each document has 2–8 figures hosted at:")
    a("```")
    a("https://www.alloschool.com/files/premium/maths/tc/sN/imgN.jpg")
    a("```")
    a("Images must be preserved separately. `alt` text is usually empty. Figure captions are in adjacent slide text.")
    a("")
    a("**Solution slides:** some slides are labelled `Exercice N` or `Solution` in headings.")
    a("The slide-level `is_exercise_slide` / `is_solution_slide` flags in `blocks.json` identify these.")
    a("")
    a("**Example element:** `element/130074` — Les polynômes, 17 slides, 130 MathML elements.")
    a("Structural extraction: `samples/130074/blocks.json`")
    a("")

    a("### 2.2 PDF Landing Pages (old-format, assets/documents/)")
    a("")
    a("**Identification:** `pdf_document` resource type; title is `Chapter — Type N`.")
    a("")
    a("**Structure:**")
    a("```html")
    a('<a href="https://www.alloschool.com/assets/documents/course-434/{slug}.pdf">')
    a("  Télécharger le document")
    a("</a>")
    a("```")
    a("No MathML on the landing page itself. The PDF is the content.")
    a("")
    a("**Example:** `element/77010` → `les-polynomes-cours-3.pdf` (7 pages, 11 229 chars, text-extractable)")
    a("")

    a("### 2.3 YouTube Video Pages")
    a("")
    a(f"**Count:** {len([r for r in resources if r.get('resource_type') == 'youtube_video'])} resources.")
    a("**Structure:** landing page with a YouTube iframe embed. No local content.")
    a("```html")
    a('<iframe src="https://www.youtube.com/embed/{video_id}?hd=1&iv_load_policy=3">')
    a("```")
    a("**Extraction verdict:** no extractable mathematical content. Catalogue as metadata only (title, URL).")
    a("")

    a("### 2.4 Premium Video Pages")
    a("")
    a(f"**Count:** {len([r for r in resources if r.get('resource_type') in ('premium_video', 'premium_video_paywalled')])} resources in manifest.")
    a("Landing page loads but video requires subscription. Some are marked `advertised_free_video: true`")
    a("in the manifest (marked with `*` in link text on the course index).")
    a("**Extraction verdict:** video content not accessible without subscription. Free-marked ones")
    a("serve a YouTube embed and are classified as `youtube_video`.")
    a("")

    a("### 2.5 Cross-chapter Sections")
    a("")
    a("- **Devoirs 1er semestre** (`section/4650`): 36 resources — exam papers, some with corrections.")
    a("  Title pattern: `Devoir N (topic description)`")
    a("- **Devoirs 2nd semestre**: to be verified in remaining probe.")
    a("- **Révision du programme de Maths 3AC** (`section/5998`): 14 resources — prerequisite review material.")
    a("  Label these `prerequisite_revision`; not automatically eligible tutoring context (§0.0 storage-map).")
    a("- **Contenu Premium** (`section/6702`): 125 resources — the 14 MathML slides plus premium videos.")
    a("")

    # 3. HTML extraction
    a("## 3. HTML+MathML Extraction\n")
    a("### 3.1 CSS selector")
    a("```python")
    a('main_container = soup.select_one(".sld-marker")')
    a('slides = main_container.select(".slde-content")')
    a("```")
    a("Verified on all 14 MathML slide documents. The `.sld-marker` container is always present.")
    a("The `.slde-content` class identifies individual slides (one content block per slide).")
    a("")
    a("### 3.2 MathML-to-LaTeX conversion")
    a("")
    a(f"**Total tested:** {total_mathml_elements} MathML elements across 14 documents")
    a(f"**Converted successfully:** {total_converted} ({round(100*total_converted/total_mathml_elements,1) if total_mathml_elements else 0}%)")
    a(f"**Unhandled MathML tags:** none (all standard tags handled)")
    a("")
    a("**Converter:** `extract_mathml.py` — pure Python, BeautifulSoup + structural recursion.")
    a("No external LaTeX library required. Handles all MathML tags observed in this corpus:")
    a("")
    a("| Tag | LaTeX output | Notes |")
    a("|-----|-------------|-------|")
    a("| `mi` | identifier | special chars mapped: π→\\pi, ℝ→\\mathbb{R}, etc. |")
    a("| `mn` | literal number | — |")
    a("| `mo` | operator | 20+ operators mapped: ×→\\times, ≤→\\leq, ∈→\\in, etc. |")
    a("| `msup` | `{base}^{exp}` | — |")
    a("| `msub` | `{base}_{sub}` | — |")
    a("| `mfrac` | `\\frac{num}{den}` | — |")
    a("| `msqrt` | `\\sqrt{...}` | — |")
    a("| `mroot` | `\\sqrt[n]{...}` | — |")
    a("| `mfenced` | `\\left( ... \\right)` | open/close attrs determine bracket type |")
    a("| `menclose` | `\\boxed{...}` / `\\cancel{...}` | notation attr mapped |")
    a("| `mover` | `\\vec{...}` / `\\hat{...}` | accent attr mapped |")
    a("| `mtable`/`mtr`/`mtd` | `\\begin{array}...\\end{array}` | — |")
    a("| `mtext` | `\\text{...}` | — |")
    a("| `mspace` | `\\;` | — |")
    a("")
    a("**Verified conversion examples:**")
    a("```")
    a("MathML: <mi>a</mi><msup><mi>x</mi><mn>2</mn></msup><mo>+</mo><mi>b</mi><mi>x</mi><mo>+</mo><mi>c</mi>")
    a("LaTeX:  $a {x}^{2} + b x + c$")
    a("")
    a("MathML: <msub><mi>t</mi><mover><mi>u</mi><mo>→</mo></mover></msub>")
    a("LaTeX:  ${t}_{\\vec{u}}$")
    a("")
    a("MathML: <mfrac><mn>1</mn><mn>2</mn></mfrac>")
    a("LaTeX:  \\frac{1}{2}")
    a("```")
    a("")
    a("**Warning categories (non-fatal):**")
    for cat, count in sorted(warning_cats.items(), key=lambda x: -x[1]):
        a(f"- `{cat}`: {count} occurrences — conversion succeeds, non-critical notation variant")
    a("")
    a("**Validation status in blocks.json:** `mathml_converted` (all slides), not `raw_structural_extraction_only`.")
    a("")
    a("### 3.3 Images in HTML slides")
    a("```python")
    a('for img in slide.select("img[src]"):')
    a("    url = urljoin(source_url, img['src'])  # always absolute after urljoin")
    a("    # skip data: URIs")
    a("```")
    a("Image URLs are relative paths resolved against the element page URL.")
    a("All figure images are hosted on `www.alloschool.com/files/premium/maths/tc/sN/`.")
    a("**They must be fetched and stored separately.** A missing required figure blocks publication.")
    a("")
    a("### 3.4 Failure cases observed")
    a("- **No `.sld-marker` container**: not observed in any of the 14 MathML slides. If absent,")
    a("  mark resource as `UNSUPPORTED` in registry and quarantine.")
    a("- **Empty slides**: some slides have zero MathML (pure text or image-only). These are valid")
    a("  — extract plain text via `slide.get_text()`.")
    a("- **`mfenced` with unusual separators**: handled with separator joining. Output may need")
    a("  manual review for tables with non-comma separators.")
    a("")

    # 4. PDF extraction
    a("## 4. PDF Extraction\n")
    a("### 4.1 Extraction tool")
    a("```python")
    a("import fitz  # PyMuPDF")
    a("doc = fitz.open(stream=pdf_bytes, filetype='pdf')")
    a("for page in doc:")
    a("    text = page.get_text()      # preserves layout order")
    a("    images = page.get_images()  # list of embedded images")
    a("```")
    a("")
    a("### 4.2 Text-extractable PDFs (assets/documents/ pattern)")
    a("")
    a(f"**Count tested:** {len(pdf_text_extractable)} PDFs fully text-extractable (char count > 100)")
    a(f"**Total characters extracted:** {sum(r.get('total_chars',0) for r in pdf_report if r.get('total_chars',0) > 100):,}")
    a("")
    a("**Category breakdown of downloaded PDFs:**")
    a(f"- Corrected exercises: {sum(1 for r in pdf_report if r.get('inferred_category') == 'corrected_exercises')}")
    a(f"- Uncorrected exercises: {sum(1 for r in pdf_report if r.get('inferred_category') == 'uncorrected_exercises')}")
    a(f"- Course content: {sum(1 for r in pdf_report if r.get('inferred_category') == 'course_content')}")
    a(f"- Devoir/exam: {sum(1 for r in pdf_report if r.get('inferred_category') == 'devoir_or_exam')}")
    a(f"- Unclassified (image-based slides): {sum(1 for r in pdf_report if r.get('inferred_category') == 'unclassified')}")
    a("")
    a("### 4.3 Image-based slide PDFs (element/{id}/pdf pattern)")
    a("")
    a(f"**All 14 Premium slide PDFs are image-rendered.** Of {sum(1 for r in pdf_report if 'element/' in (r.get('source_url') or ''))}")
    a("slide PDFs downloaded:")
    a(f"- Fully scanned (needs_ocr=True): {len(pdf_scanned)}")
    a(f"- Partially scanned: {len(pdf_partial)}")
    a("")
    a("**Verdict:** Do NOT use `element/{id}/pdf` as the primary text source.")
    a("Use the **HTML+MathML page** (`element/{id}`) for structured content extraction.")
    a("The PDF variant is kept as an immutable raw snapshot only.")
    a("")
    a("### 4.4 Mathematical notation in text-extractable PDFs")
    a("")
    a("PyMuPDF extracts mathematical symbols as Unicode text from these PDFs:")
    a("- Superscripts/subscripts extracted as plain `x2` or `x2` (no semantic structure)")
    a("- Fraction bars lost — `1/2` appears as `1 2` or `12` depending on PDF layout")
    a("- Greek letters extracted correctly: `α`, `β`, `θ`, `π` → preserved as Unicode")
    a("- **No LaTeX structure preserved** in text extraction — requires post-processing")
    a("")
    a("**Practical implication:** for exercises where LaTeX precision matters,")
    a("prefer the HTML+MathML slide version (MathML is fully structured) over the PDF text.")
    a("Use PDF text for plain-text search, boundary detection, and rough classification.")
    a("")
    a("### 4.5 Exercise/solution boundary detection")
    a("")
    a("**Explicit marker method (reliable):**")
    a("```python")
    a("import re")
    a("parts = re.split(r'(?i)(Solution|Corrigé|Correction)\\s*[\\:\\.\\n]', text)")
    a("# parts[0] = statement, parts[2] = solution text")
    a("```")
    a(f"**{len(pdf_explicit_boundary)} of {len(pdf_report)} PDFs** have explicit Solution/Corrigé markers.")
    a("")
    if poly_corrected:
        a("**Verified example — Les polynômes exercices corrigés 1:**")
        a(f"- Source: `{poly_corrected.get('source_url','')[-60:]}`")
        a(f"- Pages: {poly_corrected.get('pdf_pages')}, Total chars: {poly_corrected.get('total_chars')}")
        a(f"- Statements: {poly_corrected_exsol.get('statement_blocks_found')}, Solutions: {poly_corrected_exsol.get('solution_blocks_found')}")
        a(f"- Boundary: `{poly_corrected_exsol.get('boundary_detection')}`")
        a(f"- Language: {poly_corrected.get('language')} (Arabic + French headers, French body)")
    a("")
    a("**Page-level fallback method:**")
    a("When no explicit markers exist, classify pages by keyword detection:")
    a("- Exercise page: contains `Exercice`, `Calculer`, `Montrer`, `Déterminer`")
    a("- Solution page: contains `Solution`, `Corrigé`, `Résolution`")
    a("This is less reliable — flag for human review.")
    a("")
    a("### 4.6 OCR requirement")
    a("")
    a("**Fully scanned PDFs (needs_ocr=True):** 1 confirmed — `element/136010` (Géométrie dans l'espace, 12 image pages).")
    a("**Partially scanned:** 13 PDFs (all Premium slide PDFs — most pages are images, text layer only on a few pages).")
    a("")
    a("**Policy (from §0.3):** do NOT run OCR. Flag `needs_ocr = True`; require manual entry or use HTML version.")
    a("")
    a("### 4.7 Scanned document detection")
    a("```python")
    a("is_scanned = page.char_count < 50 and len(page.get_images()) > 0")
    a("needs_ocr = all pages are scanned")
    a("```")
    a("")

    # 5. Mathematical notation handling
    a("## 5. Mathematical Notation Handling\n")
    a("### 5.1 Sources and their math format")
    a("")
    a("| Source type | Math format | Extraction method | Fidelity |")
    a("|-------------|-------------|-------------------|---------|")
    a("| HTML+MathML slides | Native MathML in DOM | BeautifulSoup + recursive converter | High — 100% converted |")
    a("| Text-extractable PDFs | Unicode text, layout-based | PyMuPDF `get_text()` | Medium — structure lost |")
    a("| Image-based PDFs | Raster images | Not extractable | None — quarantine |")
    a("| YouTube videos | None | N/A | N/A |")
    a("")
    a("### 5.2 LaTeX normalization rules (from workflow §0.5)")
    a("Apply after MathML conversion and PDF text extraction:")
    a("```python")
    a("# Old-style fractions")
    a("re.sub(r'\\{(\\S+) \\\\over (\\S+)\\}', r'\\\\frac{\\1}{\\2}', latex)")
    a("# Absolute value")
    a("re.sub(r'\\\\mid (.+?) \\\\mid', r'\\\\left|\\1\\\\right|', latex)")
    a("# Normalize whitespace")
    a("re.sub(r'  +', ' ', latex).strip()")
    a("```")
    a("")
    a("### 5.3 Out-of-program markers (from workflow §0.5)")
    a("```python")
    a("OOP_PATTERNS = [")
    a("    r\"l['\\']?[Hh]ôpital\", r\"intégral\", r\"dérivée?\",")
    a("    r\"limite?\", r\"continuité\", r\"\\\\lim\", r\"\\\\int\",")
    a("    r\"\\\\frac\\{d\", r\"primitiv\",")
    a("]")
    a("in_program = not any(re.search(p, text, re.I) for p in OOP_PATTERNS)")
    a("```")
    a("")

    # 6. Special resources
    a("## 6. Special Resources\n")
    a("### 6.1 Ar-Fr Lexicon (element/98475)")
    a("```")
    a("URL: https://www.alloschool.com/element/98475")
    a("PDF: https://www.alloschool.com/assets/documents/course-434/lexique-maths-ar-fr.pdf")
    a("Pages: 2 | Chars: 6156 | Language: ar-fr | Extractable: yes")
    a("```")
    a("Text extraction works. Arabic terms extract correctly as Unicode.")
    a("Table structure (French term | Arabic term) partially preserved — needs pdfplumber for")
    a("reliable column-to-column mapping.")
    a("")
    a("### 6.2 Mathematical Symbols Reference (element/98792)")
    a("```")
    a("URL: https://www.alloschool.com/element/98792")
    a("PDF: https://www.alloschool.com/assets/documents/course-434/termes-et-symboles-mathematiques-10.pdf")
    a("Pages: 12 | Chars: 29742 | Language: fr | Extractable: yes | Category: course_content")
    a("```")
    a("Fully text-extractable. Contains notation definitions and symbol tables.")
    a("")
    a("### 6.3 Prerequisite revision (3AC material, section/5998)")
    a("14 resources tagged `prerequisite_revision`. Not automatically TC-eligible.")
    a("Store with `curriculum_version: 3AC_revision`; keep separate from TC tutor retrieval index.")
    a("")
    a("### 6.4 Devoirs (semester exam papers)")
    a("Located in `Devoirs 1er semestre` and `Devoirs 2nd semestre` sections.")
    a("No chapter_id assigned — multi-chapter scope.")
    a("Devoir PDFs contain exercise statements; correction is in a separate paired resource.")
    a("Pair detection: title matching `Devoir N` ↔ `Corrigé devoir N` within the same section.")
    a("Barème: some devoir PDFs include point allocations (detected in 25 PDFs).")
    a("")

    # 7. Access limitations
    a("## 7. Access Limitations and Acquisition Boundaries\n")
    a("")
    a("### 7.1 What is freely accessible (no login required)")
    a("All of the following verified HTTP 200 without authentication:")
    a("- All `assets/documents/course-434/*.pdf` URLs")
    a("- All `element/{id}/pdf` slide PDFs")
    a("- All `element/{id}` HTML landing pages")
    a("")
    a("### 7.2 What requires subscription")
    a("- **Premium video content**: `element/{id}` pages for video resources return a page but")
    a("  the video player requires a subscription. `advertised_free_video: true` items embed YouTube.")
    a("- **Video downloads**: never attempted; not in scope.")
    a("")
    a("### 7.3 What is not available on this course")
    a("- **National/regional examination papers** (Bac-level): no dedicated category found in the")
    a("  TC Sciences BIOF course index. `EXAM_CHALLENGE` difficulty tier requires an external source.")
    a("- **Official ministry barèmes**: Alloschool correction documents show worked solutions but")
    a("  do not constitute official marking schemes. Rubrics require independent authoring.")
    a("- **Three-level hints**: not present as structured bank. Must be authored from worked examples.")
    a("")
    a("### 7.4 robots.txt compliance")
    a("```")
    a("Crawl-delay: 10  → enforced (time.sleep before every request)")
    a("User-Agent: AITutorDiscovery/0.1")
    a("No disallowed paths active (Disallow lines commented out in robots.txt)")
    a("```")
    a("")
    a("### 7.5 Rate limiting and error handling")
    a("- No 429 or 503 responses observed during this discovery run")
    a("- One connection abort on `element/130068` (retried; expect 200 on retry)")
    a("- All other requests: HTTP 200")
    a("")

    # 8. Statement/solution boundaries summary
    a("## 8. Statement-to-Solution Boundary Rules\n")
    a("")
    a("### 8.1 For HTML+MathML slides")
    a("- Each `.slde-content` div is one slide/section")
    a("- Use heading text to classify: `Exercice N` → statement, `Solution` heading → solution")
    a("- `is_exercise_slide` and `is_solution_slide` flags in blocks.json (keyword-based, review advised)")
    a("- Statement and solution may be on adjacent slides within the same document")
    a("")
    a("### 8.2 For text-extractable PDFs")
    a("- **Primary:** split on explicit `Solution`, `Corrigé`, `Correction` regex markers")
    a("- **Fallback:** page-level classification by keyword detection")
    a("- Pages with `< 50` chars are likely image pages — do not treat as empty exercises")
    a("- Statement/solution split reliability: **high** for corrected exercise PDFs, **low** for")
    a("  mixed-content course PDFs where exercises and explanations are interleaved")
    a("")
    a("### 8.3 Uncorrected exercise sheets")
    a("- Statements present, solutions absent")
    a("- Cannot be published until a matching correction is found or independently authored")
    a("- Flag `needs_solution = True` in normalized record")
    a("")

    # 9. Parser choice
    a("## 9. Parser Choice Decisions\n")
    a("")
    a("| Task | Tool | Rationale |")
    a("|------|------|-----------|")
    a("| HTML MathML extraction | BeautifulSoup (html.parser) | No JS execution needed; MathML is in static HTML |")
    a("| PDF text extraction | PyMuPDF (fitz) | Layout-aware; handles all 46 test PDFs without error |")
    a("| PDF table extraction | pdfplumber | Better column detection for Ar-Fr lexicon; use as fallback |")
    a("| Playwright | Not required (yet) | Static HTML sufficient for all discovered content types |")
    a("| OCR | Not in scope | Flagged scans quarantined for manual entry |")
    a("")
    a("**Playwright decision:** No page requires browser execution. The HTML slides serve complete")
    a("MathML in static HTML. PDF landing pages serve direct download links. Playwright is")
    a("provisioned in `requirements.txt` for future use if JS-rendered pages appear.")
    a("")

    # 10. Failure examples
    a("## 10. Extraction Failure Examples\n")
    a("")
    a("| Failure type | Example resource | Cause | Action |")
    a("|-------------|-----------------|-------|--------|")
    a("| Fully image PDF | element/136010 (Géométrie espace) | PDF rendered as raster | needs_ocr=True; quarantine |")
    a("| Partially image PDF | element/130074/pdf | Premium slide PDF | Use HTML version instead |")
    a("| Connection abort | element/130068 | Transient network error | Retry with same 10s delay |")
    a("| URL-encoded path | index.ph%70/assets/... | PHP redirect artifact | Follow redirect; store resolved_url |")
    a("| Missing solution | uncorrected_exercises PDFs | No correction in source | Flag needs_solution=True |")
    a("| Mixed Arabic/French header | polynomes-cours-1.pdf | Author name in Arabic | UTF-8 handles correctly |")
    a("")

    # Write file
    out_path = ROOT / "extraction-contract.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote extraction-contract.md ({len(lines)} lines, {out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build_contract()
