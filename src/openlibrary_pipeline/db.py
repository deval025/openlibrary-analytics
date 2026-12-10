"""DuckDB connection and small SQL helpers shared by the pipeline stages."""

from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from typing import Iterator

import duckdb

from .config import Settings

log = logging.getLogger(__name__)


def connect(settings: Settings) -> duckdb.DuckDBPyConnection:
    """Open the pipeline's DuckDB database, tuned to run out-of-core on a laptop."""
    settings.duckdb_path.parent.mkdir(parents=True, exist_ok=True)
    settings.temp_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(settings.duckdb_path))
    con.execute(f"SET threads = {settings.threads}")
    con.execute(f"SET memory_limit = '{settings.memory_limit}'")
    con.execute(f"SET temp_directory = '{settings.temp_dir.as_posix()}'")
    con.execute(f"SET max_temp_directory_size = '{settings.max_temp_dir_size}'")
    # Row order does not matter for this pipeline; dropping it lets DuckDB stream and spill more freely.
    con.execute("SET preserve_insertion_order = false")
    return con


def quote(path) -> str:
    """Render a filesystem path as a SQL string literal."""
    return "'" + str(path).replace("\\", "/").replace("'", "''") + "'"


def count(con: duckdb.DuckDBPyConnection, table: str) -> int:
    return con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def column_types(con: duckdb.DuckDBPyConnection, table: str) -> dict[str, str]:
    rows = con.execute(f"DESCRIBE {table}").fetchall()
    return {name: col_type for name, col_type, *_ in rows}


@contextmanager
def timed(step: str) -> Iterator[None]:
    start = time.perf_counter()
    log.info("%s ...", step)
    yield
    log.info("%s done in %.1fs", step, time.perf_counter() - start)
