"""SQL-generating helpers.

DuckDB infers the nested schema of each dump itself, and the inferred type of a field can vary
between dumps (e.g. `description` is sometimes a plain string and sometimes a
{"type": ..., "value": ...} struct, and rare fields may be missing entirely).
These helpers inspect a relation's actual column types and emit the right expression.
"""

from __future__ import annotations

import duckdb


def column_types(relation: duckdb.DuckDBPyRelation) -> dict[str, str]:
    return {name: str(t) for name, t in zip(relation.columns, relation.types)}


def text(types: dict[str, str], column: str) -> str:
    """A column as plain text, unwrapping {"type", "value"} structs; NULL if absent."""
    col_type = types.get(column)
    if col_type is None:
        return "NULL::VARCHAR"
    if col_type.startswith("STRUCT") and "value" in col_type:
        return f'"{column}".value::VARCHAR'
    return f'"{column}"::VARCHAR'


def first(types: dict[str, str], column: str) -> str:
    """The first element of a list column (e.g. the first listed ISBN); NULL if absent."""
    return f'"{column}"[1]::VARCHAR' if column in types else "NULL::VARCHAR"


def as_list(types: dict[str, str], column: str) -> str:
    """A list column as-is; NULL if absent."""
    return f'"{column}"' if column in types else "CAST(NULL AS VARCHAR[])"


# publish_date is free text ("1954", "c1998", "May 2001", ...): take the first 4-digit run as the
# year. Integer division (//) gives labels like "1990s" rather than "1990.0s".
DECADE = """
    CASE
        WHEN year IS NULL THEN 'unknown_decade'
        WHEN year < 1800 THEN 'pre_1800'
        WHEN year >= 2000 THEN '2000_onwards'
        ELSE CAST(year // 10 * 10 AS VARCHAR) || 's'
    END
"""

YEAR = "TRY_CAST(NULLIF(regexp_extract(publish_date, '\\d{4}'), '') AS INTEGER)"
