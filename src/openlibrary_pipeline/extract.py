"""Extract stage: pull the JSON payload column out of the raw Open Library dumps into JSONL.

Each dump line is tab-separated: type, key, revision, last_modified, JSON record.
Only the JSON record is kept, so later stages can let DuckDB infer the nested schema.
DuckDB reads plain and gzip-compressed dumps directly, so they never need to be unpacked.
"""

from __future__ import annotations

import logging
from pathlib import Path

import duckdb

from .config import ENTITIES, Settings
from .db import quote, timed

log = logging.getLogger(__name__)

DUMP_SUFFIXES = (".txt", ".txt.gz")


def find_dump(raw_dir: Path, entity: str) -> Path:
    """Find the dump for an entity, e.g. ol_dump_authors_latest.txt.gz or authors.txt."""
    matches = sorted(
        p for p in raw_dir.iterdir() if entity in p.name and p.name.endswith(DUMP_SUFFIXES)
    )
    if not matches:
        raise FileNotFoundError(f"No {entity} dump (*{entity}*.txt[.gz]) found in {raw_dir}")
    if len(matches) > 1:
        log.warning("Several %s dumps found, using %s", entity, matches[-1].name)
    return matches[-1]


def extract_dump(con: duckdb.DuckDBPyConnection, dump: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    con.execute(
        f"""
        COPY (
            SELECT record
            FROM read_csv({quote(dump)},
                delim = '\\t',
                header = false,
                quote = '',
                escape = '',
                max_line_size = 10000000,
                ignore_errors = true,
                columns = {{
                    'type': 'VARCHAR', 'key': 'VARCHAR', 'revision': 'VARCHAR',
                    'last_modified': 'VARCHAR', 'record': 'VARCHAR'
                }})
            WHERE record IS NOT NULL
        ) TO {quote(output)} (FORMAT CSV, HEADER false, QUOTE '', ESCAPE '')
        """
    )


def run(con: duckdb.DuckDBPyConnection, settings: Settings) -> None:
    for entity in ENTITIES:
        dump = find_dump(settings.raw_dir, entity)
        with timed(f"Extracting {dump.name} -> {settings.jsonl_path(entity)}"):
            extract_dump(con, dump, settings.jsonl_path(entity))
