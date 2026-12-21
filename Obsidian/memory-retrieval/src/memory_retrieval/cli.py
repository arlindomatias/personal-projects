import argparse
import json
import logging

import uvicorn
from watchfiles import watch

from .config import Settings
from .database import initialize
from .embeddings import Embedder
from .ingest import ingest, scan
from .markdown import parse_note

LOGGER = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["init", "inspect", "ingest", "watch", "serve"])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    settings = Settings()
    if args.command == "init":
        initialize(settings)
    elif args.command == "inspect":
        inventory = scan(settings.corpus_root)
        notes = [
            parse_note(item["path"], item["markdown"])
            for item in inventory
            if item["markdown"] is not None
        ]
        print(
            json.dumps(
                {
                    "files": len(inventory),
                    "notes": len(notes),
                    "links": sum(len(note["links"]) for note in notes),
                }
            )
        )
    elif args.command == "serve":
        uvicorn.run("memory_retrieval.api:create_app", factory=True, host=args.host, port=args.port)
    else:
        embedder = Embedder(settings)
        if args.command == "ingest":
            print(json.dumps(ingest(settings, embedder)))
            return
        logging.basicConfig(level=logging.INFO)

        def sync():
            try:
                LOGGER.info("Sync: %s", ingest(settings, embedder))
            except Exception:
                LOGGER.exception("Sync failed; retaining the previous snapshot")

        sync()
        for _ in watch(
            settings.corpus_root.expanduser(),
            debounce=1500,
            rust_timeout=settings.sync_interval * 1000,
            yield_on_timeout=True,
            watch_filter=lambda change, path: ".git" not in path.split("/"),
        ):
            sync()
