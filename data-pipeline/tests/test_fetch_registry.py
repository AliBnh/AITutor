from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "state"))
from url_registry import Registry


def test_fetch_lease_cannot_be_overridden_by_force(tmp_path):
    path = tmp_path / "test.sqlite3"
    worker_a, worker_b = Registry(path), Registry(path)
    args = ("job", "resource", "source", "fetch", "v1")
    try:
        assert worker_a.start_stage_job(*args)
        assert not worker_b.start_stage_job(*args, force_succeeded=True)
        worker_a.complete_stage_job("job", "hash", "some.pdf")
        assert not worker_b.start_stage_job(*args)
        assert worker_b.start_stage_job(*args, force_succeeded=True)
        assert not worker_a.start_stage_job(*args, force_succeeded=True)
    finally:
        worker_a.close()
        worker_b.close()
