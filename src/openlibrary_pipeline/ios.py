"""Custom ordeq IOs for this pipeline.

All DuckDB IOs share one lazily-opened connection to the pipeline's database file, so that
relations returned by one node can be joined with tables loaded by another.
"""


import logging
import time
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import duckdb
import pandas as pd
from ordeq import IO, Input, Output

from .config import Settings

log = logging.getLogger(__name__)

Relation = duckdb.DuckDBPyRelation


@cache
def connection() -> duckdb.DuckDBPyConnection:
    """Open the pipeline's DuckDB database, tuned to run out-of-core on a laptop."""
    settings = Settings.from_env()
    settings.duckdb_path.parent.mkdir(parents=True, exist_ok=True)
    settings.temp_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(settings.duckdb_path))
    con.execute(f"SET threads = {settings.threads}").fetchall()
    con.execute(f"SET memory_limit = '{settings.memory_limit}'").fetchall()
    con.execute(f"SET temp_directory = '{settings.temp_dir.as_posix()}'").fetchall()
    con.execute(f"SET max_temp_directory_size = '{settings.max_temp_dir_size}'").fetchall()
    # Row order does not matter here; dropping it lets DuckDB stream and spill more freely.
    con.execute("SET preserve_insertion_order = false").fetchall()
    return con


def sql_path(path: Path) -> str:
    """Render a filesystem path as a SQL string literal."""
    return "'" + path.as_posix().replace("'", "''") + "'"


def copy_to(relation: Relation, path: Path, options: str) -> None:
    """Stream a relation to a file with DuckDB's COPY, without materialising it in Python."""
    path.parent.mkdir(parents=True, exist_ok=True)
    relation.create_view("_ordeq_copy_source", replace=True)
    connection().execute(f"COPY _ordeq_copy_source TO {sql_path(path)} ({options})").fetchall()


class ReloadAfterSave:
    """Mixin for IOs whose stored form differs from the value a node returns.

    After a node saves an output, ordeq hands the node's in-memory return value straight to
    downstream nodes. For these IOs that would be wrong (e.g. the un-parsed JSON strings, or a
    lazy query that would re-run on every read), so the stored data is handed on instead.
    """

    def persist(self, data) -> None:
        super().persist(self.load())


@dataclass(frozen=True)
class DuckDB(Input[duckdb.DuckDBPyConnection]):
    """The shared DuckDB connection, for nodes that join several relations in SQL."""

    def load(self) -> duckdb.DuckDBPyConnection:
        return connection()


@dataclass(frozen=True)
class DuckDBTable(ReloadAfterSave, IO[Relation]):
    """A table in the pipeline database. Saving replaces it, so every node can be re-run."""

    table: str

    def load(self) -> Relation:
        return connection().table(self.table)

    def save(self, relation: Relation) -> None:
        start = time.perf_counter()
        relation.create_view("_ordeq_table_source", replace=True)
        con = connection()
        con.execute(f"CREATE OR REPLACE TABLE {self.table} AS SELECT * FROM _ordeq_table_source").fetchall()
        rows = con.execute(f"SELECT COUNT(*) FROM {self.table}").fetchall()[0][0]
        log.info("table %-26s %14s rows  (%.1fs)", self.table, f"{rows:,}", time.perf_counter() - start)


@dataclass(frozen=True)
class OpenLibraryDump(Input[Relation]):
    """A raw Open Library dump (plain or gzipped TSV). Loads the JSON record column.

    Each line is: type, key, revision, last_modified, JSON record.
    """

    raw_dir: Path
    entity: str

    def path(self) -> Path:
        matches = sorted(
            p for p in self.raw_dir.glob(f"*{self.entity}*") if p.name.endswith((".txt", ".txt.gz"))
        )
        if not matches:
            raise FileNotFoundError(f"No {self.entity} dump (*{self.entity}*.txt[.gz]) in {self.raw_dir}")
        return matches[-1]

    def load(self) -> Relation:
        return connection().sql(
            f"""
            SELECT * FROM read_csv({sql_path(self.path())},
                delim = '\\t', header = false, quote = '', escape = '',
                max_line_size = 10000000, ignore_errors = true,
                columns = {{
                    'type': 'VARCHAR', 'key': 'VARCHAR', 'revision': 'VARCHAR',
                    'last_modified': 'VARCHAR', 'record': 'VARCHAR'
                }})
            """
        )


@dataclass(frozen=True)
class JSONLines(ReloadAfterSave, IO[Relation]):
    """A JSON-lines file. Saving writes a single-column relation of raw JSON strings;
    loading lets DuckDB infer the (nested) schema."""

    path: Path

    def load(self) -> Relation:
        return connection().sql(f"SELECT * FROM read_json_auto({sql_path(self.path)}, ignore_errors = true)")

    def save(self, relation: Relation) -> None:
        start = time.perf_counter()
        copy_to(relation, self.path, "FORMAT CSV, HEADER false, QUOTE '', ESCAPE ''")
        log.info("jsonl %-26s written  (%.1fs)", self.path.name, time.perf_counter() - start)


@dataclass(frozen=True)
class ZstdParquet(ReloadAfterSave, IO[Relation]):
    """A single ZSTD-compressed Parquet file."""

    path: Path

    def load(self) -> Relation:
        return connection().read_parquet(self.path.as_posix())

    def save(self, relation: Relation) -> None:
        start = time.perf_counter()
        copy_to(relation, self.path, "FORMAT PARQUET, COMPRESSION ZSTD")
        log.info("parquet %-24s written  (%.1fs)", self.path.name, time.perf_counter() - start)


@dataclass(frozen=True)
class PartitionedParquet(ReloadAfterSave, IO[Path]):
    """A folder with one ZSTD Parquet file per value of a partition column, e.g. `1990s.parquet`.

    Saving takes a relation that has the partition column; loading returns the folder path.
    """

    path: Path
    partition_by: str

    def load(self) -> Path:
        if not any(self.path.glob("*.parquet")):
            raise FileNotFoundError(f"No partitions in {self.path}; run the export stage first")
        return self.path

    def save(self, relation: Relation) -> None:
        self.path.mkdir(parents=True, exist_ok=True)
        for old in self.path.glob("*.parquet"):
            old.unlink()
        col = self.partition_by
        counts = relation.aggregate(f"{col}, COUNT(*) AS n", col).order(col).fetchall()
        for value, rows in counts:
            part = relation.filter(f"{col} = '{value}'").select(f"* EXCLUDE ({col})")
            copy_to(part, self.path / f"{value}.parquet", "FORMAT PARQUET, COMPRESSION ZSTD")
            log.info("partition %-22s %14s rows", f"{value}.parquet", f"{rows:,}")


@dataclass(frozen=True)
class CSVReport(IO[pd.DataFrame]):
    """A small CSV report written with pandas (creates its folder if needed)."""

    path: Path

    def load(self) -> pd.DataFrame:
        return pd.read_csv(self.path)

    def save(self, report: pd.DataFrame) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        report.to_csv(self.path, index=False)
        log.info("report %-25s %14s rows", self.path.name, f"{len(report):,}")


@dataclass(frozen=True)
class HuggingFaceDatasetRepo(Output[Path]):
    """A dataset repository on the Hugging Face Hub. Saving uploads a folder of Parquet files
    into `data/`, as they are; nothing is loaded into memory first."""

    repo_id: str
    token: str | None = field(default=None, repr=False)

    def save(self, folder: Path) -> None:
        from huggingface_hub import HfApi

        if not self.token:
            raise RuntimeError("Set HF_TOKEN in a .env file or your environment before publishing")
        api = HfApi(token=self.token)
        api.create_repo(self.repo_id, repo_type="dataset", exist_ok=True)
        api.upload_folder(
            repo_id=self.repo_id,
            repo_type="dataset",
            folder_path=folder,
            path_in_repo="data",
            allow_patterns="*.parquet",
            commit_message="Upload decade-partitioned Open Library dataset",
        )
        log.info("published https://huggingface.co/datasets/%s", self.repo_id)
