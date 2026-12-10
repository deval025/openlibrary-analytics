"""Data catalog: every dataset the pipeline reads or writes, declared in one place.

Nodes in `openlibrary_pipeline.pipeline` refer to these IOs. Paths come from `Settings`
(environment variables / .env), so swapping storage locations never touches pipeline code.
"""

from ordeq import Input

from .config import Settings
from .ios import (
    CSVReport,
    DuckDB,
    DuckDBTable,
    HuggingFaceDatasetRepo,
    JSONLines,
    OpenLibraryDump,
    PartitionedParquet,
    ZstdParquet,
)

settings = Settings.from_env()

duckdb = DuckDB()

# --- Raw: Open Library dumps (TSV, optionally gzipped) ---------------------------------------
authors_dump = OpenLibraryDump(raw_dir=settings.raw_dir, entity="authors")
works_dump = OpenLibraryDump(raw_dir=settings.raw_dir, entity="works")
editions_dump = OpenLibraryDump(raw_dir=settings.raw_dir, entity="editions")

# --- Extracted JSON records --------------------------------------------------------------------
authors_jsonl = JSONLines(path=settings.jsonl_dir / "authors.jsonl")
works_jsonl = JSONLines(path=settings.jsonl_dir / "works.jsonl")
editions_jsonl = JSONLines(path=settings.jsonl_dir / "editions.jsonl")

# Rows per entity profiled by the quality stage
sample_size = Input[int](settings.sample_size)

# --- Data quality reports ----------------------------------------------------------------------
quality_dir = settings.output_dir / "quality"
authors_null_report = CSVReport(path=quality_dir / "authors_nulls.csv")
works_null_report = CSVReport(path=quality_dir / "works_nulls.csv")
editions_null_report = CSVReport(path=quality_dir / "editions_nulls.csv")
key_integrity_report = CSVReport(path=quality_dir / "key_integrity.csv")

# --- DuckDB tables -----------------------------------------------------------------------------
authors_raw = DuckDBTable(table="authors_raw")
works_raw = DuckDBTable(table="works_raw")
editions_raw = DuckDBTable(table="editions_raw")

authors_clean = DuckDBTable(table="authors_clean")
works_clean = DuckDBTable(table="works_clean")
editions_clean = DuckDBTable(table="editions_clean")

edition_work = DuckDBTable(table="edition_work")
work_author = DuckDBTable(table="work_author")

unified_library = DuckDBTable(table="unified_library")
library_by_decade = DuckDBTable(table="library_by_decade")

# --- Outputs -----------------------------------------------------------------------------------
unified_parquet = ZstdParquet(path=settings.output_dir / "unified_library.parquet")
decade_partitions = PartitionedParquet(path=settings.output_dir / "partitions", partition_by="decade")
hf_dataset = HuggingFaceDatasetRepo(repo_id=settings.hf_repo_id, token=settings.hf_token)
