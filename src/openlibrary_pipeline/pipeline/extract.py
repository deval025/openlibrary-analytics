"""Extract: keep only the JSON record column of each raw dump and write it out as JSON lines,
so later stages can let DuckDB infer the nested schema."""

from ordeq import node

from .. import catalog
from ..ios import Relation


def json_records(dump: Relation) -> Relation:
    return dump.filter("record IS NOT NULL").select("record")


extract_authors = node(json_records, inputs=catalog.authors_dump, outputs=catalog.authors_jsonl)
extract_works = node(json_records, inputs=catalog.works_dump, outputs=catalog.works_jsonl)
extract_editions = node(json_records, inputs=catalog.editions_dump, outputs=catalog.editions_jsonl)
