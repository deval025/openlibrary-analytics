"""Publish stage: upload the decade partitions to the Hugging Face Hub.

The Parquet files are uploaded as they are rather than loaded into a `datasets.Dataset` first.
That avoids loading the 26.9M-row 2000_onwards partition into memory, which is the step that
failed in the original notebook.
"""

from __future__ import annotations

import logging

from huggingface_hub import HfApi

from .config import Settings

log = logging.getLogger(__name__)


def run(settings: Settings) -> None:
    if not settings.hf_token:
        raise RuntimeError("Set HF_TOKEN in a .env file or your environment before publishing")
    files = sorted(settings.partitions_dir.glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"No partitions in {settings.partitions_dir}; run the export stage first")

    api = HfApi(token=settings.hf_token)
    api.create_repo(settings.hf_repo_id, repo_type="dataset", exist_ok=True)
    log.info("Uploading %d partitions to %s", len(files), settings.hf_repo_id)
    api.upload_folder(
        repo_id=settings.hf_repo_id,
        repo_type="dataset",
        folder_path=settings.partitions_dir,
        path_in_repo="data",
        allow_patterns="*.parquet",
        commit_message="Upload decade-partitioned Open Library dataset",
    )
    log.info("Published: https://huggingface.co/datasets/%s", settings.hf_repo_id)
