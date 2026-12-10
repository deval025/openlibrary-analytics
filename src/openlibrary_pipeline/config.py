"""Pipeline settings, read from environment variables (optionally via a local .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ENTITIES = ("authors", "works", "editions")


def load_dotenv(path: str | Path = ".env") -> None:
    """Load KEY=VALUE pairs from a .env file into os.environ without overriding existing values."""
    path = Path(path)
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


@dataclass(frozen=True)
class Settings:
    raw_dir: Path = Path("data/raw")
    jsonl_dir: Path = Path("data/jsonl")
    output_dir: Path = Path("data/output")
    duckdb_path: Path = Path("data/openlibrary.duckdb")
    threads: int = 4
    memory_limit: str = "4GB"
    temp_dir: Path = Path("data/tmp")
    max_temp_dir_size: str = "180GB"
    sample_size: int = 100_000
    hf_repo_id: str = "Deval025/openlibrary-unified"
    hf_token: str | None = None

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        env = os.environ.get
        defaults = cls()
        return cls(
            raw_dir=Path(env("OL_RAW_DIR", defaults.raw_dir)),
            jsonl_dir=Path(env("OL_JSONL_DIR", defaults.jsonl_dir)),
            output_dir=Path(env("OL_OUTPUT_DIR", defaults.output_dir)),
            duckdb_path=Path(env("OL_DUCKDB_PATH", defaults.duckdb_path)),
            threads=int(env("OL_THREADS", defaults.threads)),
            memory_limit=env("OL_MEMORY_LIMIT", defaults.memory_limit),
            temp_dir=Path(env("OL_TEMP_DIR", defaults.temp_dir)),
            max_temp_dir_size=env("OL_MAX_TEMP_DIR_SIZE", defaults.max_temp_dir_size),
            sample_size=int(env("OL_SAMPLE_SIZE", defaults.sample_size)),
            hf_repo_id=env("HF_REPO_ID", defaults.hf_repo_id),
            hf_token=env("HF_TOKEN") or None,
        )

    def jsonl_path(self, entity: str) -> Path:
        return self.jsonl_dir / f"{entity}.jsonl"

    @property
    def unified_parquet(self) -> Path:
        return self.output_dir / "unified_library.parquet"

    @property
    def partitions_dir(self) -> Path:
        return self.output_dir / "partitions"
