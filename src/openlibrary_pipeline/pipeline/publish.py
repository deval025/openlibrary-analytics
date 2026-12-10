"""Publish: upload the decade partitions to the Hugging Face Hub as they are.

Uploading the Parquet files directly, rather than loading them into a `datasets.Dataset` first,
avoids holding the 26.9M-row 2000_onwards partition in memory, which is what failed in the
original notebook.
"""

from pathlib import Path

from ordeq import node

from .. import catalog


@node(inputs=catalog.decade_partitions, outputs=catalog.hf_dataset)
def publish_partitions(partitions: Path) -> Path:
    return partitions
