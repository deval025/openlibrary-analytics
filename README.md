# Open Library Analytics: from 79 GB of raw dumps to a clean, analysis-ready dataset

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)
![Apache Arrow](https://img.shields.io/badge/PyArrow%20%2F%20Parquet-0E6EB8?logo=apache&logoColor=white)
![Pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
[![Ordeq](https://img.shields.io/badge/powered_by-Ordeq-darkgreen)](https://github.com/ing-bank/ordeq)
[![Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20Dataset-openlibrary--unified-FFD21E)](https://huggingface.co/datasets/Deval025/openlibrary-unified)

An end-to-end batch ETL pipeline. It ingests the full [Open Library](https://openlibrary.org/developers/dumps) data dumps (**108M+ raw records** across authors, works and editions), profiles and cleans them, joins them into a single **unified table of 50.1M edition-work-author rows**, and publishes the result as a **decade-partitioned Parquet dataset on Hugging Face**.

It all runs on a single laptop with **DuckDB**: no Spark cluster, no cloud warehouse. The pipeline is built with **[Ordeq](https://github.com/ing-bank/ordeq)**: transformations are plain functions (nodes), and every dataset they read or write is declared in one data catalog.

**Published dataset:** [huggingface.co/datasets/Deval025/openlibrary-unified](https://huggingface.co/datasets/Deval025/openlibrary-unified) (public)

---

## Highlights

| | |
|---|---|
| **Raw input** | ~79 GB of tab-separated dumps with embedded, semi-structured JSON |
| **Records processed** | 14.5M authors · 39.7M works · 54.3M editions |
| **Relationships resolved** | 52.3M edition→work links · 37.5M work→author links |
| **Output** | 50.1M-row unified table, **3.65 GB** of ZSTD-compressed Parquet (≈ **95% smaller**) |
| **Partitioning** | 23 partitions by publication decade (pre-1800 … 2000+) |
| **Join stage runtime** | ~62 min on a laptop with a 4 GB DuckDB memory cap, spilling to disk |

---

## Architecture

```mermaid
flowchart LR
    A["Open Library dumps<br/>authors / works / editions<br/>(TSV + JSON, ~79 GB)"] --> B["Extract<br/>DuckDB read_csv<br/>→ JSONL"]
    B --> C["Profile & quality checks<br/>nulls · nesting · keys ·<br/>duplicates · encoding"]
    C --> D["Clean & normalise<br/>flatten structs, standardise<br/>dates & IDs"]
    D --> E["Resolve relationships<br/>edition→work→author<br/>(referential integrity)"]
    E --> F["Unified table<br/>50.1M rows"]
    F --> G["Parquet (ZSTD)<br/>partitioned by decade"]
    G --> H["🤗 Hugging Face Hub"]
```

The [full node graph](docs/pipeline_graph.md) is generated from the code with `ordeq-viz`.

### Pipeline stages

1. **Extract.** The raw dumps are 5-column TSV files with the record payload as a JSON string. DuckDB's `read_csv` streams out just the JSON column into JSONL, so the multi-GB files never have to fit in memory.
2. **Explore and profile.** Schema discovery on each entity: 23 columns for works, 66 for editions, 21 for authors.
3. **Quality checks** on 100K-record samples per entity:
   - Null analysis per column, to decide which fields are worth keeping
   - Detection of nested JSON structures (e.g. `{"type": "/type/text", "value": ...}`)
   - Key format validation and duplicate-key checks (0% duplicate keys)
   - ISBN uniqueness, value distributions, outlier lengths and non-ASCII / transliteration checks
4. **Clean.** Flatten typed structs into plain values, standardise `created` / `last_modified` timestamps, derive short IDs (`OL123W`), and keep only the fields needed downstream.
5. **Resolve relationships.** Pull edition→work and work→author keys out of nested arrays, then keep only links where **both sides exist** (referential integrity), using `SELECT DISTINCT` over inner joins.
6. **Build the unified table.** Join editions, works and authors into one denormalised, analysis-ready table.
7. **Load.** Export to ZSTD-compressed Parquet, partition by publication decade (parsed from messy free-text dates with a regex), and push each partition to the Hugging Face Hub as a split.

---

## Data quality findings

Profiling showed that Open Library data is **very sparse and inconsistently structured**. That drove the decision to produce a narrow, high-coverage unified table instead of carrying every field through.

| Entity | Notable findings |
|---|---|
| **Authors** | `bio`, `photos` and `links` are >99% null; `birth_date` is 90% null; `death_date` contains junk values such as `")"` |
| **Works** | `description` 96% null, `subjects` 53% null; **5.9% of works have no author** |
| **Editions** | 66 columns, most of them >85% null; `publish_date` is free text, so years have to be extracted with a regex |
| **All** | Many text fields are typed structs (`{"type": "/type/text", "value": …}`) that need flattening |

<details>
<summary>Null analysis screenshots</summary>

**Works**

![Works null analysis](images/Works_Null_Analysis.png)

**Authors**

![Authors null analysis](images/Authors_NULL_analysis.png)

**Editions**

![Editions null analysis](images/Editions_Null_Analysis.png)

**Nested JSON fields**

![Nested fields](images/Nested_fields_examples.png)

</details>

### Output distribution

![Records per decade](images/records_per_decade.svg)

More than half of all catalogued editions were published after 2000, so that partition is by far the largest.

---

## Output schema

| Column | Description |
|---|---|
| `edition_id` | Open Library edition key (`/books/OL…M`) |
| `edition_title` | Title of the specific edition |
| `isbn_10` / `isbn_13` | First ISBN listed for the edition, if any |
| `publisher` | First listed publisher |
| `publish_date` | Publication date as recorded (free text) |
| `work_id` / `work_title` | The abstract work the edition belongs to |
| `author_id` / `author_name` | Primary author of the work |

### Use the dataset

```python
from datasets import load_dataset

ds = load_dataset("Deval025/openlibrary-unified", split="1990.0s")
print(ds[0])
```

Or query it straight from DuckDB without downloading it first:

```sql
SELECT author_name, COUNT(*) AS editions
FROM 'hf://datasets/Deval025/openlibrary-unified/data/*.parquet'
GROUP BY author_name
ORDER BY editions DESC
LIMIT 10;
```

---

## Design decisions

- **DuckDB instead of pandas or Spark.** The data is too big for pandas to hold in memory but too small to justify a cluster. DuckDB runs out-of-core: it reads compressed files directly and spills to disk. That let the whole pipeline run on one machine with a 4 GB memory limit.
- **JSONL as an intermediate format.** Pulling out just the JSON column means DuckDB's `read_json_auto` can infer the nested schema once, rather than parsing strings in every query.
- **Profile on samples, then process everything.** Quality checks ran on 100K-row samples so iteration was fast; the cleaning SQL then ran on the full 108M records.
- **Parquet + ZSTD.** Columnar storage with strong compression gives a ~95% size reduction and fast analytical scans. It is also the native format of the Hugging Face Hub.
- **Partition by decade.** Most queries filter by time period. Decade partitions let users download or scan only what they need. They also map naturally onto dataset splits.
- **Ordeq for structure.** Each step is a small function that takes and returns DuckDB relations. All storage details (dump files, JSONL, DuckDB tables, Parquet, the Hugging Face repo) live in [`catalog.py`](src/openlibrary_pipeline/catalog.py) as IOs, and ordeq works out the execution order from which IOs the nodes share. A transformation can therefore be tested or reused without touching any files, and a storage location can change without touching pipeline code.
- **Strict referential integrity.** Links are kept only if both the edition and the work (or the work and the author) exist. Orphans are dropped, so every row in the unified table resolves to real entities.

---

## Data source

All data comes from the **[Open Library data dumps](https://openlibrary.org/developers/dumps)**, monthly full exports of the [Open Library](https://openlibrary.org) catalogue (an Internet Archive project). The pipeline uses three of them:

| Dump | File | Records (2025 snapshot) |
|---|---|---|
| Authors | `ol_dump_authors_latest.txt.gz` | 14.5M |
| Works | `ol_dump_works_latest.txt.gz` | 39.7M |
| Editions | `ol_dump_editions_latest.txt.gz` | 54.3M |

Each line of a dump holds a record's type, key, revision and last-modified timestamp, followed by the full record as JSON. The raw dumps are **not included in this repository** because of their size. Download them from the link above and see Open Library's [licensing page](https://openlibrary.org/developers/licensing) for the terms of use.

The cleaned output is published on Hugging Face as [`Deval025/openlibrary-unified`](https://huggingface.co/datasets/Deval025/openlibrary-unified).

---

## Run it yourself

```bash
git clone https://github.com/deval025/openlibrary-analytics.git
cd openlibrary-analytics

python -m venv .venv && source .venv/bin/activate
pip install -e .
```

1. Download the `authors`, `works` and `editions` dumps from the [Open Library dumps page](https://openlibrary.org/developers/dumps) into `data/raw/`. They can stay gzipped, because DuckDB reads `.txt.gz` directly.
2. Optional: create a `.env` file (git-ignored) to override settings, e.g. `HF_TOKEN=...` for publishing, `OL_MEMORY_LIMIT=8GB` or `OL_RAW_DIR=/path/to/dumps`. All variables and defaults are listed in [`config.py`](src/openlibrary_pipeline/config.py).
3. Run the pipeline:

```bash
openlibrary-pipeline all        # extract → quality → transform → export
openlibrary-pipeline publish    # upload the decade partitions to the Hugging Face Hub
```

Every stage can also run on its own, e.g. `openlibrary-pipeline transform export`. Intermediate state lives in a DuckDB database file, so a failed stage can be re-run without starting over. The ordeq CLI runs any module or single node directly:

```bash
ordeq run openlibrary_pipeline.pipeline.export
ordeq run openlibrary_pipeline.pipeline.transform:clean_works
```

The outputs are:

| Path | Contents |
|---|---|
| `data/output/quality/` | Null-rate and key-integrity reports per entity (CSV) |
| `data/output/unified_library.parquet` | The full unified table |
| `data/output/partitions/<decade>.parquet` | One file per publication decade |

> Note: DuckDB is set to spill up to 180 GB to disk, and the join stage alone took about an hour on a laptop.

To browse the original exploratory run, with all its outputs, install the notebook extras (`pip install -e ".[notebook]"`) and open [`notebooks/Data_Pipeline.ipynb`](notebooks/Data_Pipeline.ipynb).

---

## Repository structure

```
.
├── src/openlibrary_pipeline/
│   ├── pipeline/            # Ordeq nodes, one module per stage
│   │   ├── extract.py       #   Raw TSV dumps → JSONL
│   │   ├── quality.py       #   Sample profiling: null rates, key format, duplicate keys
│   │   ├── transform.py     #   Clean entities, resolve relationships, build the unified table
│   │   ├── export.py        #   ZSTD Parquet + per-decade partitions
│   │   └── publish.py       #   Upload partitions to the Hugging Face Hub
│   ├── catalog.py           # Data catalog: every dataset the pipeline reads or writes
│   ├── ios.py               # Custom ordeq IOs (DuckDB tables, JSONL, partitioned Parquet, HF Hub)
│   ├── sql.py               # Schema-aware SQL helpers (struct unwrapping, decade parsing)
│   ├── config.py            # Settings from environment variables / .env
│   └── cli.py               # `openlibrary-pipeline` command (wraps `ordeq.run`)
├── docs/
│   ├── report.pdf           # Full written project report
│   ├── presentation.pdf     # Project presentation slides
│   └── pipeline_graph.md    # Node graph generated with ordeq-viz
├── notebooks/
│   └── Data_Pipeline.ipynb  # Original exploratory run, with outputs
├── images/                  # Data-quality screenshots and charts used in this README
└── pyproject.toml           # Project metadata and dependencies
```

## Known limitations and next steps

- In the original notebook run, the `2000_onwards` partition (26.9M rows) failed to load as a single `datasets` split, so it is **not yet on the Hub**. The `publish` stage fixes this by uploading the Parquet files directly; it needs a re-run to publish.
- The published splits use labels like `1800.0s` because of a float cast in the notebook. The pipeline package now produces `1800s`.
- Only the *first* author and publisher of each record are kept. A bridge table would preserve many-to-many relationships.
- Next: schedule the ordeq pipeline with an orchestrator (Dagster or Airflow) and data-quality tests (e.g. Great Expectations), so the pipeline can run on a schedule as new dumps are released.

## Documentation

| Document | Contents |
|---|---|
| [Project report (PDF)](docs/report.pdf) | Full write-up: methodology, data-quality analysis, design choices and results |
| [Presentation slides (PDF)](docs/presentation.pdf) | Project presentation: from raw Open Library dumps to a unified dataset |
| [Pipeline graph](docs/pipeline_graph.md) | Every node and dataset in the pipeline, generated from the code |
| [Exploratory notebook](notebooks/Data_Pipeline.ipynb) | The original end-to-end run, with all outputs |

## License

The code in this repository is released under the [MIT License](LICENSE). The Open Library data it processes is subject to Open Library's own [terms](https://openlibrary.org/developers/licensing).

---

*Built as a university Data Engineering course project.*
