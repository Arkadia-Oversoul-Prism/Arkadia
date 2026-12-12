"""Run the isolated runtime worker."""
from __future__ import annotations

import logging

from .server import WorkerConfig, serve


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    serve(WorkerConfig.from_env())


if __name__ == "__main__":
    main()
