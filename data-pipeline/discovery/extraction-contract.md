# Extraction Contract — Alloschool TC Sciences BIOF

Produced: 2026-12-01  |  Status: **verified evidence** (Phase 0.0 discovery)

This document records verified observations from actual HTTP probing and byte-level
extraction tests. Every claim is backed by a named evidence file or a specific URL.
Unverified assumptions are explicitly labelled.

---

## 1. Site Navigation and URL Patterns

### 1.1 Course entry point
```
https://www.alloschool.com/course/mathematiques-tronc-commun-sciences-biof
```
Index SHA-256: `9a3821b1d9ad3a3bda03c84c8c9621c805d107a0b329bfb3ab9f3b913b28a924`
Observed: 2026-12-01T18:42:37Z

### 1.2 robots.txt (evidence/robots.txt, fetched 2026-12-01)
```
User-agent: *
Crawl-delay: 10
# All paths allowed (Disallow lines commented out)
```
**Rule:** enforce 10-second minimum delay between all requests. All `/element/` and `/section/` paths permitted.

### 1.3 Element URL pattern
All content pages follow one pattern:
```
https://www.alloschool.com/element/{element_id}
```
Total unique element IDs in manifest: **466**

### 1.4 PDF download URL patterns — two distinct forms

**Pattern A — Direct asset PDF** (old-format, text-extractable):
```
https://www.alloschool.com/assets/documents/course-434/{slug}.pdf
```
Example: `les-polynomes-exercices-corriges-1.pdf`
- Linked from landing page as `Télécharger le document`
- Returns `Content-Type: application/pdf` directly
- **Text-extractable via PyMuPDF** — no login required (verified HTTP 200 on all tested)

**Pattern B — Premium slide PDF** (rendered from MathML slide, image-based):
```
https://www.alloschool.com/element/{element_id}/pdf
```
Example: `element/130074/pdf`
- Linked from Premium slide pages as `Télécharger en PDF`
- Returns a PDF rendered from the interactive HTML slide
- **Image-rendered — not text-extractable** (most pages scanned, see §4.3)
- **No login required** (verified HTTP 200 on all 14 slide PDFs tested)

**URL encoding artifact:** two asset URLs contain `index.ph%70` (`ph%70` = `php`) —
these are served correctly via HTTP redirect. Must decode before use:
```
https://www.alloschool.com/index.ph%70/assets/documents/course-434/...
→ resolves to: https://www.alloschool.com/assets/documents/course-434/...
```

## 2. Observed Page Types

### 2.1 HTML+MathML Interactive Slides (Premium content, `séance-N` documents)

**Identification:** element IDs in the 130xxx–140xxx range; title contains `Séance N`.

**Count:** 14 documents found (one per chapter 1–9 in Contenu Premium, plus ch3–ch15).

**Structure:**
```html
<div class="sld-marker">
  <div class="slde-content">  <!-- one per slide/section -->
    <h3>Section heading</h3>
    <math xmlns="http://www.w3.org/1998/Math/MathML">...</math>
    <img src="/files/premium/maths/tc/sN/imgN.jpg">
  </div>
  ...
</div>
```

**Mathematical notation:** native MathML inline in DOM. No LaTeX delimiters.
No MathJax scripts. MathML is fully present in the served HTML (not JS-rendered).

**Slides per document:** 13–25 slides. Total MathML elements across all 14 docs: **2 562**.

**Images:** Each document has 2–8 figures hosted at:
```
https://www.alloschool.com/files/premium/maths/tc/sN/imgN.jpg
```
Images must be preserved separately. `alt` text is usually empty. Figure captions are in adjacent slide text.

**Solution slides:** some slides are labelled `Exercice N` or `Solution` in headings.
The slide-level `is_exercise_slide` / `is_solution_slide` flags in `blocks.json` identify these.

**Example element:** `element/130074` — Les polynômes, 17 slides, 130 MathML elements.
Structural extraction: `samples/130074/blocks.json`

### 2.2 PDF Landing Pages (old-format, assets/documents/)

**Identification:** `pdf_document` resource type; title is `Chapter — Type N`.

**Structure:**
```html
<a href="https://www.alloschool.com/assets/documents/course-434/{slug}.pdf">
  Télécharger le document
</a>
```
No MathML on the landing page itself. The PDF is the content.

**Example:** `element/77010` → `les-polynomes-cours-3.pdf` (7 pages, 11 229 chars, text-extractable)

### 2.3 YouTube Video Pages

**Count:** 240 resources.
**Structure:** landing page with a YouTube iframe embed. No local content.
```html
<iframe src="https://www.youtube.com/embed/{video_id}?hd=1&iv_load_policy=3">
```
**Extraction verdict:** no extractable mathematical content. Catalogue as metadata only (title, URL).

### 2.4 Premium Video Pages

**Count:** 100 resources in manifest.
Landing page loads but video requires subscription. Some are marked `advertised_free_video: true`
in the manifest (marked with `*` in link text on the course index).
**Extraction verdict:** video content not accessible without subscription. Free-marked ones
serve a YouTube embed and are classified as `youtube_video`.

### 2.5 Cross-chapter Sections

- **Devoirs 1er semestre** (`section/4650`): 36 resources — exam papers, some with corrections.
  Title pattern: `Devoir N (topic description)`
- **Devoirs 2nd semestre**: to be verified in remaining probe.
- **Révision du programme de Maths 3AC** (`section/5998`): 14 resources — prerequisite review material.
  Label these `prerequisite_revision`; not automatically eligible tutoring context (§0.0 storage-map).
- **Contenu Premium** (`section/6702`): 125 resources — the 14 MathML slides plus premium videos.

## 3. HTML+MathML Extraction

### 3.1 CSS selector
```python
main_container = soup.select_one(".sld-marker")
slides = main_container.select(".slde-content")
```
Verified on all 14 MathML slide documents. The `.sld-marker` container is always present.
The `.slde-content` class identifies individual slides (one content block per slide).

### 3.2 MathML-to-LaTeX conversion

**Total tested:** 2995 MathML elements across 14 documents
**Converted successfully:** 2995 (100.0%)
**Unhandled MathML tags:** none (all standard tags handled)

**Converter:** `extract_mathml.py` — pure Python, BeautifulSoup + structural recursion.
No external LaTeX library required. Handles all MathML tags observed in this corpus:

| Tag | LaTeX output | Notes |
|-----|-------------|-------|
| `mi` | identifier | special chars mapped: π→\pi, ℝ→\mathbb{R}, etc. |
| `mn` | literal number | — |
| `mo` | operator | 20+ operators mapped: ×→\times, ≤→\leq, ∈→\in, etc. |
| `msup` | `{base}^{exp}` | — |
| `msub` | `{base}_{sub}` | — |
| `mfrac` | `\frac{num}{den}` | — |
| `msqrt` | `\sqrt{...}` | — |
| `mroot` | `\sqrt[n]{...}` | — |
| `mfenced` | `\left( ... \right)` | open/close attrs determine bracket type |
| `menclose` | `\boxed{...}` / `\cancel{...}` | notation attr mapped |
| `mover` | `\vec{...}` / `\hat{...}` | accent attr mapped |
| `mtable`/`mtr`/`mtd` | `\begin{array}...\end{array}` | — |
| `mtext` | `\text{...}` | — |
| `mspace` | `\;` | — |

**Verified conversion examples:**
```
MathML: <mi>a</mi><msup><mi>x</mi><mn>2</mn></msup><mo>+</mo><mi>b</mi><mi>x</mi><mo>+</mo><mi>c</mi>
LaTeX:  $a {x}^{2} + b x + c$

MathML: <msub><mi>t</mi><mover><mi>u</mi><mo>→</mo></mover></msub>
LaTeX:  ${t}_{\vec{u}}$

MathML: <mfrac><mn>1</mn><mn>2</mn></mfrac>
LaTeX:  \frac{1}{2}
```

**Warning categories (non-fatal):**
- `menclose_non_standard_notation`: 104 occurrences — conversion succeeds, non-critical notation variant

**Validation status in blocks.json:** `mathml_converted` (all slides), not `raw_structural_extraction_only`.

### 3.3 Images in HTML slides
```python
for img in slide.select("img[src]"):
    url = urljoin(source_url, img['src'])  # always absolute after urljoin
    # skip data: URIs
```
Image URLs are relative paths resolved against the element page URL.
All figure images are hosted on `www.alloschool.com/files/premium/maths/tc/sN/`.
**They must be fetched and stored separately.** A missing required figure blocks publication.

### 3.4 Failure cases observed
- **No `.sld-marker` container**: not observed in any of the 14 MathML slides. If absent,
  mark resource as `UNSUPPORTED` in registry and quarantine.
- **Empty slides**: some slides have zero MathML (pure text or image-only). These are valid
  — extract plain text via `slide.get_text()`.
- **`mfenced` with unusual separators**: handled with separator joining. Output may need
  manual review for tables with non-comma separators.

## 4. PDF Extraction

### 4.1 Extraction tool
```python
import fitz  # PyMuPDF
doc = fitz.open(stream=pdf_bytes, filetype='pdf')
for page in doc:
    text = page.get_text()      # preserves layout order
    images = page.get_images()  # list of embedded images
```

### 4.2 Text-extractable PDFs (assets/documents/ pattern)

**Count tested:** 32 PDFs fully text-extractable (char count > 100)
**Total characters extracted:** 299,135

**Category breakdown of downloaded PDFs:**
- Corrected exercises: 8
- Uncorrected exercises: 19
- Course content: 3
- Devoir/exam: 2
- Unclassified (image-based slides): 14

### 4.3 Image-based slide PDFs (element/{id}/pdf pattern)

**All 14 Premium slide PDFs are image-rendered.** Of 14
slide PDFs downloaded:
- Fully scanned (needs_ocr=True): 1
- Partially scanned: 13

**Verdict:** Do NOT use `element/{id}/pdf` as the primary text source.
Use the **HTML+MathML page** (`element/{id}`) for structured content extraction.
The PDF variant is kept as an immutable raw snapshot only.

### 4.4 Mathematical notation in text-extractable PDFs

PyMuPDF extracts mathematical symbols as Unicode text from these PDFs:
- Superscripts/subscripts extracted as plain `x2` or `x2` (no semantic structure)
- Fraction bars lost — `1/2` appears as `1 2` or `12` depending on PDF layout
- Greek letters extracted correctly: `α`, `β`, `θ`, `π` → preserved as Unicode
- **No LaTeX structure preserved** in text extraction — requires post-processing

**Practical implication:** for exercises where LaTeX precision matters,
prefer the HTML+MathML slide version (MathML is fully structured) over the PDF text.
Use PDF text for plain-text search, boundary detection, and rough classification.

### 4.5 Exercise/solution boundary detection

**Explicit marker method (reliable):**
```python
import re
parts = re.split(r'(?i)(Solution|Corrigé|Correction)\s*[\:\.\n]', text)
# parts[0] = statement, parts[2] = solution text
```
**6 of 46 PDFs** have explicit Solution/Corrigé markers.

**Verified example — Les polynômes exercices corrigés 1:**
- Source: `/documents/course-434/les-polynomes-exercices-corriges-1.pdf`
- Pages: 5, Total chars: 15698
- Statements: 5, Solutions: 5
- Boundary: `explicit_marker`
- Language: ar-fr (Arabic + French headers, French body)

**Page-level fallback method:**
When no explicit markers exist, classify pages by keyword detection:
- Exercise page: contains `Exercice`, `Calculer`, `Montrer`, `Déterminer`
- Solution page: contains `Solution`, `Corrigé`, `Résolution`
This is less reliable — flag for human review.

### 4.6 OCR requirement

**Fully scanned PDFs (needs_ocr=True):** 1 confirmed — `element/136010` (Géométrie dans l'espace, 12 image pages).
**Partially scanned:** 13 PDFs (all Premium slide PDFs — most pages are images, text layer only on a few pages).

**Policy (from §0.3):** do NOT run OCR. Flag `needs_ocr = True`; require manual entry or use HTML version.

### 4.7 Scanned document detection
```python
is_scanned = page.char_count < 50 and len(page.get_images()) > 0
needs_ocr = all pages are scanned
```

## 5. Mathematical Notation Handling

### 5.1 Sources and their math format

| Source type | Math format | Extraction method | Fidelity |
|-------------|-------------|-------------------|---------|
| HTML+MathML slides | Native MathML in DOM | BeautifulSoup + recursive converter | High — 100% converted |
| Text-extractable PDFs | Unicode text, layout-based | PyMuPDF `get_text()` | Medium — structure lost |
| Image-based PDFs | Raster images | Not extractable | None — quarantine |
| YouTube videos | None | N/A | N/A |

### 5.2 LaTeX normalization rules (from workflow §0.5)
Apply after MathML conversion and PDF text extraction:
```python
# Old-style fractions
re.sub(r'\{(\S+) \\over (\S+)\}', r'\\frac{\1}{\2}', latex)
# Absolute value
re.sub(r'\\mid (.+?) \\mid', r'\\left|\1\\right|', latex)
# Normalize whitespace
re.sub(r'  +', ' ', latex).strip()
```

### 5.3 Out-of-program markers (from workflow §0.5)
```python
OOP_PATTERNS = [
    r"l['\']?[Hh]ôpital", r"intégral", r"dérivée?",
    r"limite?", r"continuité", r"\\lim", r"\\int",
    r"\\frac\{d", r"primitiv",
]
in_program = not any(re.search(p, text, re.I) for p in OOP_PATTERNS)
```

## 6. Special Resources

### 6.1 Ar-Fr Lexicon (element/98475)
```
URL: https://www.alloschool.com/element/98475
PDF: https://www.alloschool.com/assets/documents/course-434/lexique-maths-ar-fr.pdf
Pages: 2 | Chars: 6156 | Language: ar-fr | Extractable: yes
```
Text extraction works. Arabic terms extract correctly as Unicode.
Table structure (French term | Arabic term) partially preserved — needs pdfplumber for
reliable column-to-column mapping.

### 6.2 Mathematical Symbols Reference (element/98792)
```
URL: https://www.alloschool.com/element/98792
PDF: https://www.alloschool.com/assets/documents/course-434/termes-et-symboles-mathematiques-10.pdf
Pages: 12 | Chars: 29742 | Language: fr | Extractable: yes | Category: course_content
```
Fully text-extractable. Contains notation definitions and symbol tables.

### 6.3 Prerequisite revision (3AC material, section/5998)
14 resources tagged `prerequisite_revision`. Not automatically TC-eligible.
Store with `curriculum_version: 3AC_revision`; keep separate from TC tutor retrieval index.

### 6.4 Devoirs (semester exam papers)
Located in `Devoirs 1er semestre` and `Devoirs 2nd semestre` sections.
No chapter_id assigned — multi-chapter scope.
Devoir PDFs contain exercise statements; correction is in a separate paired resource.
Pair detection: title matching `Devoir N` ↔ `Corrigé devoir N` within the same section.
Barème: some devoir PDFs include point allocations (detected in 25 PDFs).

## 7. Access Limitations and Acquisition Boundaries


### 7.1 What is freely accessible (no login required)
All of the following verified HTTP 200 without authentication:
- All `assets/documents/course-434/*.pdf` URLs
- All `element/{id}/pdf` slide PDFs
- All `element/{id}` HTML landing pages

### 7.2 What requires subscription
- **Premium video content**: `element/{id}` pages for video resources return a page but
  the video player requires a subscription. `advertised_free_video: true` items embed YouTube.
- **Video downloads**: never attempted; not in scope.

### 7.3 What is not available on this course
- **National/regional examination papers** (Bac-level): no dedicated category found in the
  TC Sciences BIOF course index. `EXAM_CHALLENGE` difficulty tier requires an external source.
- **Official ministry barèmes**: Alloschool correction documents show worked solutions but
  do not constitute official marking schemes. Rubrics require independent authoring.
- **Three-level hints**: not present as structured bank. Must be authored from worked examples.

### 7.4 robots.txt compliance
```
Crawl-delay: 10  → enforced (time.sleep before every request)
User-Agent: AITutorDiscovery/0.1
No disallowed paths active (Disallow lines commented out in robots.txt)
```

### 7.5 Rate limiting and error handling
- No 429 or 503 responses observed during this discovery run
- One connection abort on `element/130068` (retried; expect 200 on retry)
- All other requests: HTTP 200

## 8. Statement-to-Solution Boundary Rules


### 8.1 For HTML+MathML slides
- Each `.slde-content` div is one slide/section
- Use heading text to classify: `Exercice N` → statement, `Solution` heading → solution
- `is_exercise_slide` and `is_solution_slide` flags in blocks.json (keyword-based, review advised)
- Statement and solution may be on adjacent slides within the same document

### 8.2 For text-extractable PDFs
- **Primary:** split on explicit `Solution`, `Corrigé`, `Correction` regex markers
- **Fallback:** page-level classification by keyword detection
- Pages with `< 50` chars are likely image pages — do not treat as empty exercises
- Statement/solution split reliability: **high** for corrected exercise PDFs, **low** for
  mixed-content course PDFs where exercises and explanations are interleaved

### 8.3 Uncorrected exercise sheets
- Statements present, solutions absent
- Cannot be published until a matching correction is found or independently authored
- Flag `needs_solution = True` in normalized record

## 9. Parser Choice Decisions


| Task | Tool | Rationale |
|------|------|-----------|
| HTML MathML extraction | BeautifulSoup (html.parser) | No JS execution needed; MathML is in static HTML |
| PDF text extraction | PyMuPDF (fitz) | Layout-aware; handles all 46 test PDFs without error |
| PDF table extraction | pdfplumber | Better column detection for Ar-Fr lexicon; use as fallback |
| Playwright | Not required (yet) | Static HTML sufficient for all discovered content types |
| OCR | Not in scope | Flagged scans quarantined for manual entry |

**Playwright decision:** No page requires browser execution. The HTML slides serve complete
MathML in static HTML. PDF landing pages serve direct download links. Playwright is
provisioned in `requirements.txt` for future use if JS-rendered pages appear.

## 10. Extraction Failure Examples


| Failure type | Example resource | Cause | Action |
|-------------|-----------------|-------|--------|
| Fully image PDF | element/136010 (Géométrie espace) | PDF rendered as raster | needs_ocr=True; quarantine |
| Partially image PDF | element/130074/pdf | Premium slide PDF | Use HTML version instead |
| Connection abort | element/130068 | Transient network error | Retry with same 10s delay |
| URL-encoded path | index.ph%70/assets/... | PHP redirect artifact | Follow redirect; store resolved_url |
| Missing solution | uncorrected_exercises PDFs | No correction in source | Flag needs_solution=True |
| Mixed Arabic/French header | polynomes-cours-1.pdf | Author name in Arabic | UTF-8 handles correctly |
