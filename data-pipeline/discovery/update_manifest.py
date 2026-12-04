"""
Phase 0.0 — Update resource-manifest.jsonl from all evidence collected.

Reads every *.json in evidence/ and matches to resources by source_url or observed_urls.
Also matches PDF download URLs back to their parent resource.
Writes updated resource-manifest.jsonl with terminal access_status, resolved_url,
content_type, content_hash, download_status, destination, checked_at for every probed resource.
"""
import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
RAW_PDF = ROOT / "raw" / "pdf"


def load_all_evidence() -> dict:
    """Load all evidence meta JSONs keyed by requested_url."""
    evidence = {}
    for jf in EVIDENCE.glob("*.json"):
        try:
            m = json.loads(jf.read_text(encoding="utf-8"))
            url = m.get("requested_url")
            if url:
                evidence[url] = m
        except Exception:
            pass
    return evidence


def build_pdf_url_to_evidence(evidence: dict) -> dict:
    """Build a map from PDF download URL -> evidence meta (for the downloaded PDF itself)."""
    pdf_ev = {}
    for url, m in evidence.items():
        # Only PDF downloads (not landing pages)
        ct = m.get("content_type", "") or ""
        if "pdf" in ct.lower() or m.get("pdf_pages"):
            pdf_ev[url] = m
        # Also handle the element/{id}/pdf pattern responses
        if re.search(r"/element/\d+/pdf$", url) and m.get("pdf_pages"):
            pdf_ev[url] = m
    return pdf_ev


def classify_access_status(m: dict) -> str:
    """Determine terminal access status from evidence."""
    if not m:
        return "discovered_not_checked"
    if m.get("error"):
        err = m["error"]
        if "robots_disallowed" in err:
            return "robots_disallowed"
        if "external" in err.lower():
            return "external_redirect"
        if "RemoteDisconnected" in err or "aborted" in err.lower() or "Connection aborted" in err:
            return "connection_error_retriable"
        if "rate_limited" in err:
            return "rate_limited"
        return "error"
    status = m.get("status")
    if status == 200:
        ct = m.get("content_type", "") or ""
        if "pdf" in ct.lower() or m.get("pdf_pages"):
            return "pdf_downloaded_200"
        paywall = m.get("paywall_detected", False)
        if paywall:
            return "landing_http_200_paywall_detected"
        math_count = (m.get("math") or {}).get("mathml", 0)
        if math_count > 10:
            return "landing_html_mathml_200"
        embeds = m.get("embeds") or []
        if any("youtube" in (e.get("src") or "") for e in embeds):
            return "landing_youtube_embed_200"
        # Check if it has PDF download links
        pdf_links = m.get("pdf_download_links") or []
        if pdf_links:
            return "landing_pdf_available_200"
        return "landing_http_200"
    if status == 403:
        return "access_forbidden_403"
    if status == 404:
        return "not_found_404"
    if status == 302 or status == 301:
        return "redirect_unresolved"
    if status:
        return f"http_{status}"
    return "unknown"


def infer_resource_type_from_evidence(m: dict, current_type: str) -> str:
    """Refine resource_type from actual evidence."""
    if not m or m.get("error"):
        return current_type
    ct = m.get("content_type", "") or ""
    if "pdf" in ct.lower() or m.get("pdf_pages"):
        return "pdf_document"
    math_count = (m.get("math") or {}).get("mathml", 0)
    if math_count > 10:
        return "html_mathml_document"
    embeds = m.get("embeds") or []
    if any("youtube" in (e.get("src") or "") for e in embeds):
        return "youtube_video"
    # Premium video: page exists but no PDF or MathML
    if current_type == "premium_video":
        # Check if it has an embed that's not YouTube → premium video player
        if embeds:
            return "premium_video"
        # No embed, no PDF, no MathML → likely a premium video landing (content requires subscription)
        status = m.get("status")
        if status == 200:
            paywall = m.get("paywall_detected", False)
            if paywall:
                return "premium_video_paywalled"
        return current_type
    return current_type


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    # Load resources
    manifest_path = ROOT / "resource-manifest.jsonl"
    resources = [json.loads(l) for l in manifest_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    print(f"Loaded {len(resources)} resources")

    # Load all evidence
    evidence = load_all_evidence()
    print(f"Loaded {len(evidence)} evidence entries")

    pdf_evidence = build_pdf_url_to_evidence(evidence)
    print(f"PDF evidence entries: {len(pdf_evidence)}")

    # Build lookup: observed_url -> resource
    obs_url_to_resource = {}
    for r in resources:
        for url in (r.get("observed_urls") or []):
            obs_url_to_resource[url] = r
        obs_url_to_resource[r["source_url"]] = r

    # Build PDF download links -> parent resource
    # From element landing pages, extract pdf_download_links
    pdf_link_to_resource = {}
    for r in resources:
        src = r["source_url"]
        m = evidence.get(src)
        if not m:
            continue
        for pdf_url in (m.get("pdf_download_links") or []):
            pdf_link_to_resource[pdf_url] = r
        # element/{id}/pdf → same resource
        eid_match = re.search(r"/element/(\d+)", src)
        if eid_match:
            pdf_slide_url = f"https://www.alloschool.com/element/{eid_match.group(1)}/pdf"
            if pdf_slide_url in pdf_evidence:
                pdf_link_to_resource[pdf_slide_url] = r

    updated = 0
    paywall_detected = 0
    errors = 0
    pdf_linked = 0

    for r in resources:
        src = r["source_url"]
        m = evidence.get(src)

        if m is None:
            # Resource never probed
            continue

        # Update access status
        old_status = r.get("access_status", "discovered_not_checked")
        new_status = classify_access_status(m)
        r["access_status"] = new_status
        r["checked_at"] = m.get("checked_at")
        r["resolved_url"] = m.get("resolved_url")
        r["content_type"] = m.get("content_type")
        r["http_status"] = m.get("status")

        if m.get("error"):
            r["error_detail"] = m["error"]
            errors += 1
        else:
            r.pop("error_detail", None)

        if new_status == "landing_http_200_paywall_detected":
            paywall_detected += 1

        # Refine resource_type
        r["resource_type"] = infer_resource_type_from_evidence(m, r.get("resource_type", "unknown"))

        # Update content category from title if still unclassified
        # (reuse analyze_cached logic)
        if r.get("content_category") == "unclassified":
            title = r.get("title", "").casefold()
            for needle, kind in [
                ("lexique", "glossary"),
                ("symboles", "notation_reference"),
                ("corrigé devoir", "test_correction"),
                ("devoir", "test_paper"),
                ("non corrig", "uncorrected_exercises"),
                ("corrigé série", "series_correction"),
                ("série", "exercise_series"),
                ("cours et exercices", "mixed_course_exercises"),
                ("exercices corrig", "corrected_exercises"),
                ("résumé", "summary"),
                ("méthode", "method_sheet"),
                ("bilan", "prerequisite_revision"),
                ("cours", "course"),
                ("séance", "course"),  # premium slides are course content
            ]:
                if needle in title:
                    r["content_category"] = kind
                    break

        # Set download_status and destination for the landing page HTML
        if m.get("status") == 200 and not m.get("error"):
            ev_file = m.get("evidence_file", "")
            sha = m.get("sha256", "")
            if ev_file and ev_file.endswith(".html"):
                r["download_status"] = "landing_html_saved"
                r["content_hash"] = sha
                r["destination"] = ev_file
            elif ev_file and ev_file.endswith(".pdf"):
                r["download_status"] = "pdf_downloaded"
                r["content_hash"] = sha
                r["destination"] = ev_file

        # Link PDF downloads back to this resource
        eid_match = re.search(r"/element/(\d+)", src)
        if eid_match:
            pdf_slide_url = f"https://www.alloschool.com/element/{eid_match.group(1)}/pdf"
            if pdf_slide_url in pdf_evidence:
                pm = pdf_evidence[pdf_slide_url]
                r["pdf_download_url"] = pdf_slide_url
                r["pdf_sha256"] = pm.get("sha256")
                r["pdf_pages"] = pm.get("pdf_pages")
                r["pdf_is_scanned"] = pm.get("is_scanned", False)
                r["pdf_download_status"] = "downloaded_200"
                pdf_linked += 1

        # Link assets/documents PDF downloads
        pdf_links_on_page = m.get("pdf_download_links") or []
        for purl in pdf_links_on_page:
            if purl in pdf_evidence:
                pm = pdf_evidence[purl]
                r["pdf_download_url"] = purl
                r["pdf_sha256"] = pm.get("sha256")
                r["pdf_pages"] = pm.get("pdf_pages")
                r["pdf_is_scanned"] = pm.get("is_scanned", False)
                r["pdf_download_status"] = "downloaded_200"
                pdf_linked += 1
                break

        updated += 1

    # Write updated manifest
    manifest_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in resources),
        encoding="utf-8",
    )

    # Summary
    from collections import Counter
    status_counts = Counter(r.get("access_status", "?") for r in resources)
    type_counts = Counter(r.get("resource_type", "?") for r in resources)
    dl_counts = Counter(r.get("download_status", "not_downloaded") for r in resources)

    print(f"\nUpdated {updated} resources")
    print(f"Paywall detected: {paywall_detected}")
    print(f"Errors: {errors}")
    print(f"PDF download links resolved: {pdf_linked}")
    print("\nAccess status breakdown:")
    for k, v in sorted(status_counts.items(), key=lambda x: -x[1]):
        print(f"  {k}: {v}")
    print("\nResource type breakdown:")
    for k, v in sorted(type_counts.items(), key=lambda x: -x[1]):
        print(f"  {k}: {v}")
    print("\nDownload status breakdown:")
    for k, v in sorted(dl_counts.items(), key=lambda x: -x[1]):
        print(f"  {k}: {v}")

    print("\nManifest saved.")


if __name__ == "__main__":
    main()
