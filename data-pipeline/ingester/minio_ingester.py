"""MinIO ingester: uploads raw PDFs/HTML/figures with content-hash keys."""
import os
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent.parent
RAW = PIPELINE / "raw"

BUCKETS = {
    "pdf": "alloschool-raw-pdfs",
    "html": "alloschool-raw-html",
    "assets": "alloschool-raw-assets",
}


def upload_all(endpoint: str = None, access_key: str = None, secret_key: str = None,
               secure: bool = False):
    endpoint = endpoint or os.environ.get("MINIO_ENDPOINT", "localhost:9000")
    access_key = access_key or os.environ.get("MINIO_ACCESS_KEY", "minioadmin")
    secret_key = secret_key or os.environ.get("MINIO_SECRET_KEY", "minioadmin")

    from minio import Minio
    from minio.error import S3Error

    client = Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)

    for bucket in BUCKETS.values():
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)

    uploaded = skipped = 0
    for kind, bucket in BUCKETS.items():
        src = RAW / kind
        if not src.exists():
            continue
        for f in src.rglob("*"):
            if not f.is_file():
                continue
            object_key = f"{kind}/sha256/{f.stem[:2]}/{f.name}"
            try:
                client.stat_object(bucket, object_key)
                skipped += 1
                continue
            except S3Error:
                pass
            client.fput_object(bucket, object_key, str(f))
            uploaded += 1
    print(f"MinIO upload: {uploaded} uploaded, {skipped} already present")
    return uploaded


if __name__ == "__main__":
    upload_all()
