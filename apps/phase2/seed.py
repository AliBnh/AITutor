"""Import and verify the reviewed full-year library in an explicitly selected database."""
import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import pipeline  # noqa: F401
import db_ingester
from sqlalchemy import create_engine, text
from export_curated_drafts import export_drafts
from publish_curated_library import publish_curated_library
from common import database_url


def seed(url):
    with TemporaryDirectory(prefix="aitutor-curated-") as root:
        previous = db_ingester.STAGING
        db_ingester.STAGING = Path(root) / "catalogue"
        try:
            courses, exercises = export_drafts(db_ingester.STAGING)
            if not db_ingester.ingest(url):
                raise RuntimeError("Curated import failed")
        finally:
            db_ingester.STAGING = previous
    db_engine = create_engine(url)
    try:
        with db_engine.begin() as db:
            decisions = publish_curated_library(db)
            if len(decisions) != exercises or set(decisions.values()) != {"PASS"}:
                raise RuntimeError("Curated release verification failed")
            available = db.execute(text("""SELECT count(*) FROM curriculum.course_summary_skills l
                JOIN curriculum.course_summaries c ON c.id=l.summary_id
                WHERE c.import_key LIKE 'curated-course-%'""")).scalar_one()
            if available != courses:
                raise RuntimeError("Some curated course summaries did not acquire their skill links")
    finally:
        db_engine.dispose()
    return courses, exercises


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.parse_args()
    courses, exercises = seed(database_url())
    print(f"Validated {courses} course summaries and {exercises} exercises.")
