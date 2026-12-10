"""Transform: load the full JSON records, clean each entity, resolve the edition -> work -> author
relationships with referential integrity, and build the unified table."""

import duckdb
from ordeq import node

from .. import catalog
from .. import sql
from ..ios import Relation


def load(records: Relation) -> Relation:
    """Materialise the JSON records as a table, so the files are parsed only once."""
    return records


load_authors = node(load, inputs=catalog.authors_jsonl, outputs=catalog.authors_raw)
load_works = node(load, inputs=catalog.works_jsonl, outputs=catalog.works_raw)
load_editions = node(load, inputs=catalog.editions_jsonl, outputs=catalog.editions_raw)


@node(inputs=catalog.authors_raw, outputs=catalog.authors_clean)
def clean_authors(raw: Relation) -> Relation:
    t = sql.column_types(raw)
    return raw.filter("key IS NOT NULL").select(
        f"""
        key                                AS author_id,
        replace(key, '/authors/', '')      AS author_code,
        {sql.text(t, 'name')}              AS author_name,
        {sql.text(t, 'personal_name')}     AS personal_name,
        {sql.text(t, 'birth_date')}        AS birth_date,
        {sql.text(t, 'death_date')}        AS death_date,
        {sql.text(t, 'created')}           AS created_date,
        {sql.text(t, 'last_modified')}     AS last_modified_date
        """
    )


@node(inputs=catalog.works_raw, outputs=catalog.works_clean)
def clean_works(raw: Relation) -> Relation:
    t = sql.column_types(raw)
    return raw.filter("key IS NOT NULL").select(
        f"""
        key                                AS work_id,
        replace(key, '/works/', '')        AS work_code,
        {sql.text(t, 'title')}             AS work_title,
        {sql.text(t, 'subtitle')}          AS subtitle,
        {sql.text(t, 'description')}       AS description,
        {sql.as_list(t, 'subjects')}       AS subjects,
        {sql.text(t, 'created')}           AS created_date,
        {sql.text(t, 'last_modified')}     AS last_modified_date
        """
    )


@node(inputs=catalog.editions_raw, outputs=catalog.editions_clean)
def clean_editions(raw: Relation) -> Relation:
    t = sql.column_types(raw)
    return raw.filter("key IS NOT NULL").select(
        f"""
        key                                AS edition_id,
        replace(key, '/books/', '')        AS edition_code,
        {sql.text(t, 'title')}             AS edition_title,
        {sql.text(t, 'subtitle')}          AS subtitle,
        {sql.first(t, 'publishers')}       AS publisher,
        {sql.text(t, 'publish_date')}      AS publish_date,
        {sql.first(t, 'isbn_10')}          AS isbn_10,
        {sql.first(t, 'isbn_13')}          AS isbn_13,
        {sql.text(t, 'created')}           AS created_date,
        {sql.text(t, 'last_modified')}     AS last_modified_date
        """
    )


# The nodes below join several relations, so they take the DuckDB connection as an input and
# refer to the other inputs by their Python variable names (DuckDB "replacement scans").


@node(
    inputs=[catalog.duckdb, catalog.editions_raw, catalog.editions_clean, catalog.works_clean],
    outputs=catalog.edition_work,
)
def link_editions_to_works(
    con: duckdb.DuckDBPyConnection, editions_raw: Relation, editions: Relation, works: Relation
) -> Relation:
    """Primary work of each edition, kept only if both the edition and the work exist."""
    return con.sql(
        """
        SELECT DISTINCT r.edition_id, r.work_id
        FROM (
            SELECT key AS edition_id, works[1].key AS work_id
            FROM editions_raw
            WHERE len(works) > 0
        ) r
        JOIN editions USING (edition_id)
        JOIN works USING (work_id)
        """
    )


@node(
    inputs=[catalog.duckdb, catalog.works_raw, catalog.works_clean, catalog.authors_clean],
    outputs=catalog.work_author,
)
def link_works_to_authors(
    con: duckdb.DuckDBPyConnection, works_raw: Relation, works: Relation, authors: Relation
) -> Relation:
    """Primary author of each work, kept only if both the work and the author exist."""
    return con.sql(
        """
        SELECT DISTINCT r.work_id, r.author_id
        FROM (
            SELECT key AS work_id, authors[1].author.key AS author_id
            FROM works_raw
            WHERE len(authors) > 0
        ) r
        JOIN works USING (work_id)
        JOIN authors USING (author_id)
        """
    )


@node(
    inputs=[
        catalog.duckdb,
        catalog.edition_work,
        catalog.work_author,
        catalog.editions_clean,
        catalog.works_clean,
        catalog.authors_clean,
    ],
    outputs=catalog.unified_library,
)
def build_unified_library(
    con: duckdb.DuckDBPyConnection,
    edition_work: Relation,
    work_author: Relation,
    editions: Relation,
    works: Relation,
    authors: Relation,
) -> Relation:
    """One denormalised row per edition -> work -> author chain."""
    return con.sql(
        """
        SELECT
            e.edition_id, e.edition_title, e.isbn_10, e.isbn_13, e.publisher, e.publish_date,
            w.work_id, w.work_title,
            a.author_id, a.author_name
        FROM edition_work
        JOIN editions e USING (edition_id)
        JOIN works w USING (work_id)
        JOIN work_author USING (work_id)
        JOIN authors a USING (author_id)
        """
    )
