"""Run with python -m app.creation_worker from the backend directory."""
import argparse
import logging
import signal
from threading import Event, Thread
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from .core.readiness import validate_startup
from .core.config import settings
from .services.creation_queue import TYPES, run_once


def main():
    parser = argparse.ArgumentParser(description="Zhixian creation worker")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--workspace")
    args = parser.parse_args()
    workspace = Path(__file__).resolve().parents[1]
    if args.workspace and Path(args.workspace).resolve() != workspace:
        raise SystemExit("Worker workspace does not match this backend installation")
    logging.basicConfig(level=logging.INFO)
    if settings.is_production:
        validate_startup()
    stop = Event()
    for kind in (signal.SIGTERM, signal.SIGINT):
        signal.signal(kind, lambda *_: stop.set())
    if args.once:
        run_once()
        return

    def drain(task_types):
        while not stop.is_set():
            try:
                worked = run_once(task_types=task_types)
            except SQLAlchemyError as error:
                logging.error("Creation worker database failure: %s", type(error).__name__)
                stop.wait(2)
                continue
            if not worked:
                stop.wait(.6)

    cover_worker = Thread(target=drain, args=(("cover",),), name="song-cover-worker", daemon=True)
    cover_worker.start()
    try:
        drain(TYPES)
    finally:
        stop.set()
        cover_worker.join(timeout=10)


if __name__ == "__main__":
    main()
