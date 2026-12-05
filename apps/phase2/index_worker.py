"""Index validated exercise versions with a retryable, bounded outbox worker."""
import argparse
import logging
import time

from qdrant_client import models

import pipeline  # noqa: F401
from common import engine
from deliver_publication_outbox import deliver_pending
from rag import collection, embedder, lookup, qdrant


def drain():
    client = qdrant()
    name = collection()
    if not client.collection_exists(name):
        client.create_collection(name, vectors_config=models.VectorParams(size=768, distance=models.Distance.COSINE))
    with engine().begin() as db:
        return deliver_pending(db, client, name, lambda value: next(embedder().passage_embed(value)).tolist(),
                               batch_size=25, find_current=lookup)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--once", action="store_true", help="drain currently pending work and exit")
    options = cli.parse_args()
    while True:
        try:
            size = drain()
        except Exception:
            if options.once:
                raise
            logging.exception("Publication index batch failed; retrying")
            time.sleep(5)
            continue
        if not size:
            if options.once:
                break
            time.sleep(3)


if __name__ == "__main__":
    main()
