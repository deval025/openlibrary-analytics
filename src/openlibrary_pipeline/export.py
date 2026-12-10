"""Export stage: write the unified table to ZSTD Parquet, plus one file per publication decade."""

from __future__ import annotations

import logging

import duckdb

from .config import Settings
from .db import quote, timed

log = logging.getLogger(__name__)

# publish_date is free text ("1954", "c1998", "May 2001", ...), so take the first 4-digit run as the year.
# Integer division (//) keeps labels like "1990s" rather than "1990.0s".
DECADE_SQL = """
    CASE
        WHEN year IS NULL THEN 'unknown_decade'
        WHEN year < 1800 THEN 'pre_1800'
        WHEN year >= 2000 THEN '2000_onwards'
        ELSE CAST(year // 10 * 10 AS VARCHAR) || 's'
    END
"""


def add_decades(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        f"""
        CREATE OR REPLACE TEMP VIEW library_by_decade AS
        SELECT * EXCLUDE (year), {DECADE_SQL} AS decade
        FROM (
            SELECT *, TRY_CAST(NULLIF(regexp_extract(publish_date, '\\d{{4}}'), '') AS INTEGER) AS year
            FROM unified_library
        )
        """
    )


def run(con: duckdb.DuckDBPyConnection, settings: Settings) -> None:
    settings.partitions_dir.mkdir(parents=True, exist_ok=True)

    with timed(f"Writing {settings.unified_parquet}"):
        con.execute(
            f"COPY unified_library TO {quote(settings.unified_parquet)} (FORMAT PARQUET, COMPRESSION ZSTD)"
        )

    add_decades(con)
    decades = con.execute(
        "SELECT decade, COUNT(*) FROM library_by_decade GROUP BY decade ORDER BY decade"
    ).fetchall()
    for decade, rows in decades:
        path = settings.partitions_dir / f"{decade}.parquet"
        con.execute(
            f"""
            COPY (SELECT * EXCLUDE (decade) FROM library_by_decade WHERE decade = '{decade}')
            TO {quote(path)} (FORMAT PARQUET, COMPRESSION ZSTD)
            """
        )
        log.info("  %-15s %12s rows -> %s", decade, f"{rows:,}", path.name)
