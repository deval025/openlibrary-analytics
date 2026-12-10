"""Command-line entry point: `openlibrary-pipeline <stage>` or `python -m openlibrary_pipeline <stage>`."""

from __future__ import annotations

import argparse
import logging

from . import export, extract, publish, quality, transform
from .config import Settings
from .db import connect, timed

RUNNERS = {
    "extract": extract.run,
    "quality": quality.run,
    "transform": transform.run,
    "export": export.run,
    "publish": lambda con, settings: publish.run(settings),
}
STAGES = tuple(RUNNERS)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="openlibrary-pipeline",
        description="Turn the raw Open Library dumps into a unified, decade-partitioned Parquet dataset.",
    )
    parser.add_argument(
        "stages",
        nargs="+",
        choices=(*STAGES, "all"),
        help="Stages to run, in order. 'all' runs extract, quality, transform and export (not publish).",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )

    stages = list(STAGES[:-1]) if "all" in args.stages else args.stages
    settings = Settings.from_env()

    with timed(f"Pipeline ({', '.join(stages)})"):
        con = connect(settings)
        try:
            for stage in stages:
                RUNNERS[stage](con, settings)
        finally:
            con.close()


if __name__ == "__main__":
    main()
