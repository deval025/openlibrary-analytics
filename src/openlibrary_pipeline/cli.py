"""Command-line entry point: `openlibrary-pipeline <stage> ...` or `python -m openlibrary_pipeline`.

A thin wrapper around `ordeq.run`: each stage is a module of ordeq nodes, and ordeq works out the
execution order from the IOs that the nodes share.
"""

from __future__ import annotations

import argparse
import logging
import time

from ordeq import run

from .pipeline import export, extract, publish, quality, transform

STAGES = {
    "extract": extract,
    "quality": quality,
    "transform": transform,
    "export": export,
    "publish": publish,
}
ALL = ("extract", "quality", "transform", "export")

log = logging.getLogger("openlibrary_pipeline")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="openlibrary-pipeline",
        description="Turn the raw Open Library dumps into a unified, decade-partitioned Parquet dataset.",
    )
    parser.add_argument(
        "stages",
        nargs="+",
        choices=(*STAGES, "all"),
        help=f"Stages to run. 'all' runs {', '.join(ALL)} (not publish).",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Print the node graph and debug logs")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )

    names = list(ALL) if "all" in args.stages else list(dict.fromkeys(args.stages))
    start = time.perf_counter()
    log.info("Running stages: %s", ", ".join(names))
    run(*(STAGES[name] for name in names), verbose=args.verbose)
    log.info("Done in %.1fs", time.perf_counter() - start)


if __name__ == "__main__":
    main()
