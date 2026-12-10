"""Export: write the unified table to ZSTD Parquet, plus one Parquet file per publication decade."""

from ordeq import node

from .. import catalog
from .. import sql
from ..ios import Relation


@node(inputs=catalog.unified_library, outputs=catalog.unified_parquet)
def export_unified(unified: Relation) -> Relation:
    return unified


@node(inputs=catalog.unified_library, outputs=catalog.library_by_decade)
def assign_decade(unified: Relation) -> Relation:
    return unified.select(f"*, {sql.YEAR} AS year").select(f"* EXCLUDE (year), {sql.DECADE} AS decade")


@node(inputs=catalog.library_by_decade, outputs=catalog.decade_partitions)
def partition_by_decade(library: Relation) -> Relation:
    return library
