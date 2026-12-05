"""Bridge to the existing curated ingestion and version-bound publication rules."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
PIPELINE = ROOT / "data-pipeline"
sys.path[:0] = [str(PIPELINE / name) for name in ("audit", "ingester", "structurer")]
