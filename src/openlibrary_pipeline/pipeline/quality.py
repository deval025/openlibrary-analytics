"""Quality: profile a sample of each entity. These findings drove the cleaning decisions
in the transform stage (which fields to keep, which structs to unwrap)."""

import pandas as pd
from ordeq import node

from .. import catalog
from ..ios import Relation


def null_rates(records: Relation, sample_size: int) -> pd.DataFrame:
    """Null count and percentage per column on a sample, most-null first."""
    sample = records.limit(sample_size)
    selects = ", ".join(f'COUNT(*) - COUNT("{c}")' for c in sample.columns)
    total = sample.aggregate("COUNT(*)").fetchall()[0][0]
    nulls = sample.aggregate(selects).fetchall()[0]
    report = pd.DataFrame(
        {"column": sample.columns, "type": [str(t) for t in sample.types], "null_count": nulls}
    )
    report["null_pct"] = (100 * report["null_count"] / max(total, 1)).round(2)
    return report.sort_values("null_count", ascending=False, ignore_index=True)


authors_null_rates = node(
    null_rates, inputs=[catalog.authors_jsonl, catalog.sample_size], outputs=catalog.authors_null_report
)
works_null_rates = node(
    null_rates, inputs=[catalog.works_jsonl, catalog.sample_size], outputs=catalog.works_null_report
)
editions_null_rates = node(
    null_rates, inputs=[catalog.editions_jsonl, catalog.sample_size], outputs=catalog.editions_null_report
)


@node(
    inputs=[catalog.authors_jsonl, catalog.works_jsonl, catalog.editions_jsonl, catalog.sample_size],
    outputs=catalog.key_integrity_report,
)
def key_integrity(authors: Relation, works: Relation, editions: Relation, sample_size: int) -> pd.DataFrame:
    """Per entity, on a sample: rows, keys without the expected prefix, and duplicate keys."""
    rows = []
    for entity, sample, prefix in (
        ("authors", authors, "/authors/"),
        ("works", works, "/works/"),
        ("editions", editions, "/books/"),
    ):
        total, bad, dupes = sample.limit(sample_size).aggregate(
            f"""
            COUNT(*),
            COUNT(*) FILTER (WHERE key IS NULL OR NOT starts_with(key, '{prefix}')),
            COUNT(*) - COUNT(DISTINCT key)
            """
        ).fetchall()[0]
        rows.append({"entity": entity, "rows": total, "non_standard_keys": bad, "duplicate_keys": dupes})
    return pd.DataFrame(rows)
