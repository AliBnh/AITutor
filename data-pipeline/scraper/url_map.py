"""Loads the verified source-map.json; no guessed chapter URLs."""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent.parent
SOURCE_MAP = PIPELINE / "discovery" / "source-map.json"
MANIFEST = PIPELINE / "discovery" / "resource-manifest.jsonl"


def load_source_map() -> dict:
    return json.loads(SOURCE_MAP.read_text(encoding="utf-8"))


def load_manifest() -> list:
    return [json.loads(l) for l in MANIFEST.read_text(encoding="utf-8").splitlines() if l.strip()]


def chapter_sections() -> list:
    """The 15 chapter sections with normalized chapter ids."""
    sm = load_source_map()
    return [s for s in sm["sections"] if s.get("chapter_id") is not None]


def resources_by_chapter() -> dict:
    """{chapter_id: [resource, ...]} from the manifest."""
    out = {}
    for r in load_manifest():
        for cid in (r.get("chapter_ids") or []):
            out.setdefault(cid, []).append(r)
    return out


def fetch_targets(status: str = None, resource_type: str = None) -> list:
    """Resources matching filters, ordered by chapter then id."""
    res = load_manifest()
    if status:
        res = [r for r in res if r.get("access_status") == status]
    if resource_type:
        res = [r for r in res if r.get("resource_type") == resource_type]
    return sorted(res, key=lambda r: (min(r.get("chapter_ids") or [99]), r["resource_id"]))


if __name__ == "__main__":
    sm = load_source_map()
    print(f"source-map: {len(sm['sections'])} sections, "
          f"{sum(len(s['resource_ids']) for s in sm['sections'])} resource refs")
    print(f"manifest: {len(load_manifest())} resources")
    ch = chapter_sections()
    print(f"chapters: {len(ch)} (ids {ch[0]['chapter_id']}..{ch[-1]['chapter_id']})")
