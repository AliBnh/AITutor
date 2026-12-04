"""SHA-256(chapter + statement) deduplication. Reject on collision, log groups."""
import hashlib
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


class Deduplicator:
    """Statement-level dedup. A collision means the same exercise content;
    the second occurrence is recorded as a duplicate, not an error."""

    def __init__(self, store_path: Path = None):
        self.store_path = store_path
        self.seen = {}       # digest -> first record_id
        self.groups = []     # duplicate groups
        if store_path and store_path.exists():
            state = json.loads(store_path.read_text(encoding="utf-8"))
            self.seen = state.get("seen", {})
            self.groups = state.get("groups", [])

    @staticmethod
    def statement_digest(chapter_index, statement_latex: str) -> str:
        normalized = " ".join(statement_latex.split())
        return hashlib.sha256(
            f"{chapter_index}|{normalized}".encode("utf-8")
        ).hexdigest()

    def check(self, record_id: str, chapter_index: int, statement_latex: str) -> dict:
        """Returns {is_duplicate, duplicate_of, digest}."""
        digest = self.statement_digest(chapter_index, statement_latex)
        if digest in self.seen:
            first = self.seen[digest]
            self.groups.append({"first": first, "duplicate": record_id,
                                "chapter": chapter_index, "digest": digest})
            return {"is_duplicate": True, "duplicate_of": first, "digest": digest}
        self.seen[digest] = record_id
        return {"is_duplicate": False, "duplicate_of": None, "digest": digest}

    def save(self):
        if self.store_path:
            self.store_path.parent.mkdir(parents=True, exist_ok=True)
            self.store_path.write_text(
                json.dumps({"seen": self.seen, "groups": self.groups},
                           ensure_ascii=False, indent=2),
                encoding="utf-8")
