"""Transform stage: load the JSONL files, clean each entity, resolve relationships and build
the unified edition -> work -> author table.

DuckDB infers the nested schema itself, and the inferred type of a field can vary between dumps
(e.g. `description` is sometimes a plain string and sometimes {"type": ..., "value": ...}).
The helpers below inspect the actual column type and generate the right SQL for it.
"""

from __future__ import annotations

import logging

import duckdb

from .config import ENTITIES, Settings
from .db import column_types, count, quote, timed

log = logging.getLogger(__name__)


def text_expr(types: dict[str, str], column: str) -> str:
    """SQL expression that yields a column as plain text, unwrapping {"type", "value"} structs."""
    col_type = types.get(column)
    if col_type is None:
        return "NULL::VARCHAR"
    if col_type.startswith("STRUCT") and "value" in col_type:
        return f'"{column}".value::VARCHAR'
    if col_type == "VARCHAR":
        return f'"{column}"'
    return f'"{column}"::VARCHAR'


def list_expr(types: dict[str, str], column: str) -> str:
    """SQL expression for a list column, or NULL if the column is missing from this dump."""
    return f'"{column}"' if column in types else "CAST(NULL AS VARCHAR[])"


def first_expr(types: dict[str, str], column: str) -> str:
    """SQL expression for the first element of a list column (e.g. the first listed ISBN)."""
    return f'"{column}"[1]::VARCHAR' if column in types else "NULL::VARCHAR"


def load_raw(con: duckdb.DuckDBPyConnection, settings: Settings) -> None:
    for entity in ENTITIES:
        with timed(f"Loading {entity}"):
            con.execute(
                f"""
                CREATE OR REPLACE TABLE {entity}_raw AS
                SELECT * FROM read_json_auto({quote(settings.jsonl_path(entity))}, ignore_errors = true)
                """
            )
            log.info("  %s_raw: %s rows", entity, f"{count(con, f'{entity}_raw'):,}")


def clean_authors(con: duckdb.DuckDBPyConnection) -> None:
    t = column_types(con, "authors_raw")
    con.execute(
        f"""
        CREATE OR REPLACE TABLE authors_clean AS
        SELECT
            key                              AS author_id,
            replace(key, '/authors/', '')    AS author_code,
            {text_expr(t, 'name')}           AS author_name,
            {text_expr(t, 'personal_name')}  AS personal_name,
            {text_expr(t, 'birth_date')}     AS birth_date,
            {text_expr(t, 'death_date')}     AS death_date,
            {text_expr(t, 'created')}        AS created_date,
            {text_expr(t, 'last_modified')}  AS last_modified_date
        FROM authors_raw
        WHERE key IS NOT NULL
        """
    )


def clean_works(con: duckdb.DuckDBPyConnection) -> None:
    t = column_types(con, "works_raw")
    con.execute(
        f"""
        CREATE OR REPLACE TABLE works_clean AS
        SELECT
            key                              AS work_id,
            replace(key, '/works/', '')      AS work_code,
            {text_expr(t, 'title')}          AS work_title,
            {text_expr(t, 'subtitle')}       AS subtitle,
            {text_expr(t, 'description')}    AS description,
            {list_expr(t, 'subjects')}       AS subjects,
            {text_expr(t, 'created')}        AS created_date,
            {text_expr(t, 'last_modified')}  AS last_modified_date
        FROM works_raw
        WHERE key IS NOT NULL
        """
    )


def clean_editions(con: duckdb.DuckDBPyConnection) -> None:
    t = column_types(con, "editions_raw")
    con.execute(
        f"""
        CREATE OR REPLACE TABLE editions_clean AS
        SELECT
            key                              AS edition_id,
            replace(key, '/books/', '')      AS edition_code,
            {text_expr(t, 'title')}          AS edition_title,
            {text_expr(t, 'subtitle')}       AS subtitle,
            {first_expr(t, 'publishers')}  AS publisher,
            {text_expr(t, 'publish_date')}   AS publish_date,
            {first_expr(t, 'isbn_10')}     AS isbn_10,
            {first_expr(t, 'isbn_13')}     AS isbn_13,
            {text_expr(t, 'created')}        AS created_date,
            {text_expr(t, 'last_modified')}  AS last_modified_date
        FROM editions_raw
        WHERE key IS NOT NULL
        """
    )


def extract_relationships(con: duckdb.DuckDBPyConnection) -> None:
    """Pull the primary work of each edition and the primary author of each work out of nested
    arrays, keeping only links whose both ends exist (referential integrity)."""
    con.execute(
        """
        CREATE OR REPLACE TABLE edition_work AS
        SELECT DISTINCT r.edition_id, r.work_id
        FROM (
            SELECT key AS edition_id, works[1].key AS work_id
            FROM editions_raw
            WHERE len(works) > 0
        ) r
        JOIN editions_clean e USING (edition_id)
        JOIN works_clean w USING (work_id)
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE work_author AS
        SELECT DISTINCT r.work_id, r.author_id
        FROM (
            SELECT key AS work_id, authors[1].author.key AS author_id
            FROM works_raw
            WHERE len(authors) > 0
        ) r
        JOIN works_clean w USING (work_id)
        JOIN authors_clean a USING (author_id)
        """
    )
    log.info("  edition_work: %s links", f"{count(con, 'edition_work'):,}")
    log.info("  work_author: %s links", f"{count(con, 'work_author'):,}")


def build_unified(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        CREATE OR REPLACE TABLE unified_library AS
        SELECT
            e.edition_id,
            e.edition_title,
            e.isbn_10,
            e.isbn_13,
            e.publisher,
            e.publish_date,
            w.work_id,
            w.work_title,
            a.author_id,
            a.author_name
        FROM edition_work ew
        JOIN editions_clean e USING (edition_id)
        JOIN works_clean w USING (work_id)
        JOIN work_author wa USING (work_id)
        JOIN authors_clean a USING (author_id)
        """
    )
    log.info("  unified_library: %s rows", f"{count(con, 'unified_library'):,}")


def run(con: duckdb.DuckDBPyConnection, settings: Settings) -> None:
    load_raw(con, settings)
    with timed("Cleaning authors"):
        clean_authors(con)
    with timed("Cleaning works"):
        clean_works(con)
    with timed("Cleaning editions"):
        clean_editions(con)
    with timed("Resolving relationships"):
        extract_relationships(con)
    with timed("Building unified table"):
        build_unified(con)
    # The raw copies are only needed for relationship extraction; free the disk space.
    for entity in ENTITIES:
        con.execute(f"DROP TABLE IF EXISTS {entity}_raw")
