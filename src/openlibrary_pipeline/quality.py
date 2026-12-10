"""Quality stage: profile a sample of each entity and write the findings as CSV reports.

Checks: per-column null rates, key format, duplicate keys, and which columns hold nested structs.
These findings drove the cleaning decisions in transform.py.
"""

from __future__ import annotations

import logging

import duckdb
import pandas as pd

from .config import ENTITIES, Settings
from .db import column_types, count, quote, timed

log = logging.getLogger(__name__)

KEY_PREFIXES = {"authors": "/authors/", "works": "/works/", "editions": "/books/"}


def load_sample(con: duckdb.DuckDBPyConnection, settings: Settings, entity: str) -> str:
    table = f"{entity}_sample"
    con.execute(
        f"""
        CREATE OR REPLACE TABLE {table} AS
        SELECT * FROM read_json_auto({quote(settings.jsonl_path(entity))}, ignore_errors = true)
        LIMIT {settings.sample_size}
        """
    )
    return table


def null_report(con: duckdb.DuckDBPyConnection, table: str) -> pd.DataFrame:
    columns = list(column_types(con, table))
    selects = ", ".join(f'COUNT(*) - COUNT("{c}") AS "{c}"' for c in columns)
    total = count(con, table)
    nulls = con.execute(f"SELECT {selects} FROM {table}").fetchone()
    report = pd.DataFrame({"column_name": columns, "null_count": nulls})
    report["null_pct"] = (100 * report["null_count"] / max(total, 1)).round(2)
    return report.sort_values("null_count", ascending=False, ignore_index=True)


def key_report(con: duckdb.DuckDBPyConnection, table: str, prefix: str) -> dict[str, int]:
    total, bad_format, duplicates = con.execute(
        f"""
        SELECT
            COUNT(*),
            COUNT(*) FILTER (WHERE key IS NULL OR NOT starts_with(key, '{prefix}')),
            COUNT(*) - COUNT(DISTINCT key)
        FROM {table}
        """
    ).fetchone()
    return {"rows": total, "non_standard_keys": bad_format, "duplicate_keys": duplicates}


def nested_columns(con: duckdb.DuckDBPyConnection, table: str) -> list[str]:
    return [name for name, t in column_types(con, table).items() if t.startswith(("STRUCT", "MAP")) or t.endswith("[]")]


def run(con: duckdb.DuckDBPyConnection, settings: Settings) -> dict[str, dict]:
    report_dir = settings.output_dir / "quality"
    report_dir.mkdir(parents=True, exist_ok=True)
    summary: dict[str, dict] = {}
    for entity in ENTITIES:
        with timed(f"Profiling {entity} (sample of {settings.sample_size:,})"):
            table = load_sample(con, settings, entity)
            nulls = null_report(con, table)
            nulls.to_csv(report_dir / f"{entity}_nulls.csv", index=False)
            keys = key_report(con, table, KEY_PREFIXES[entity])
            nested = nested_columns(con, table)
            mostly_null = nulls.loc[nulls["null_pct"] > 95, "column_name"].tolist()
            summary[entity] = {**keys, "nested_columns": nested, "columns_over_95pct_null": mostly_null}
            log.info(
                "%s: %d rows, %d duplicate keys, %d non-standard keys, %d/%d columns >95%% null",
                entity, keys["rows"], keys["duplicate_keys"], keys["non_standard_keys"],
                len(mostly_null), len(nulls),
            )
            con.execute(f"DROP TABLE {table}")
    pd.DataFrame(summary).T.to_csv(report_dir / "summary.csv")
    log.info("Quality reports written to %s", report_dir)
    return summary
