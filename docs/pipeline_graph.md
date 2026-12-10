# Pipeline graph

Generated with [ordeq-viz](https://ing-bank.github.io/ordeq/) from the node and catalog definitions in `src/openlibrary_pipeline`. Rounded boxes are nodes; rectangles are IOs (datasets), coloured by IO type.

Regenerate with:

```bash
pip install -e ".[viz]"
python -c "from ordeq_viz import viz; print(viz('openlibrary_pipeline.pipeline', 'openlibrary_pipeline.catalog', fmt='mermaid-md'))"
```

```mermaid
graph TB
	subgraph legend["Legend"]
		direction TB
		node_type@{shape: rounded, label: "Node"}
		io_type_0@{shape: rect, label: "CSVReport"}
		io_type_1@{shape: rect, label: "DuckDB"}
		io_type_2@{shape: rect, label: "DuckDBTable"}
		io_type_3@{shape: rect, label: "HuggingFaceDatasetRepo"}
		io_type_4@{shape: rect, label: "Input"}
		io_type_5@{shape: rect, label: "JSONLines"}
		io_type_6@{shape: rect, label: "OpenLibraryDump"}
		io_type_7@{shape: rect, label: "PartitionedParquet"}
		io_type_8@{shape: rect, label: "ZstdParquet"}
	end

	openlibrary_pipeline.catalog:editions_dump --> openlibrary_pipeline.pipeline.extract:extract_editions
	openlibrary_pipeline.pipeline.extract:extract_editions --> openlibrary_pipeline.catalog:editions_jsonl
	openlibrary_pipeline.catalog:works_dump --> openlibrary_pipeline.pipeline.extract:extract_works
	openlibrary_pipeline.pipeline.extract:extract_works --> openlibrary_pipeline.catalog:works_jsonl
	openlibrary_pipeline.catalog:authors_dump --> openlibrary_pipeline.pipeline.extract:extract_authors
	openlibrary_pipeline.pipeline.extract:extract_authors --> openlibrary_pipeline.catalog:authors_jsonl
	openlibrary_pipeline.catalog:editions_jsonl --> openlibrary_pipeline.pipeline.transform:load_editions
	openlibrary_pipeline.pipeline.transform:load_editions --> openlibrary_pipeline.catalog:editions_raw
	openlibrary_pipeline.catalog:works_jsonl --> openlibrary_pipeline.pipeline.transform:load_works
	openlibrary_pipeline.pipeline.transform:load_works --> openlibrary_pipeline.catalog:works_raw
	openlibrary_pipeline.catalog:authors_jsonl --> openlibrary_pipeline.pipeline.transform:load_authors
	openlibrary_pipeline.pipeline.transform:load_authors --> openlibrary_pipeline.catalog:authors_raw
	openlibrary_pipeline.catalog:editions_raw --> openlibrary_pipeline.pipeline.transform:clean_editions
	openlibrary_pipeline.pipeline.transform:clean_editions --> openlibrary_pipeline.catalog:editions_clean
	openlibrary_pipeline.catalog:works_raw --> openlibrary_pipeline.pipeline.transform:clean_works
	openlibrary_pipeline.pipeline.transform:clean_works --> openlibrary_pipeline.catalog:works_clean
	openlibrary_pipeline.catalog:authors_raw --> openlibrary_pipeline.pipeline.transform:clean_authors
	openlibrary_pipeline.pipeline.transform:clean_authors --> openlibrary_pipeline.catalog:authors_clean
	openlibrary_pipeline.catalog:duckdb --> openlibrary_pipeline.pipeline.transform:link_editions_to_works
	openlibrary_pipeline.catalog:editions_raw --> openlibrary_pipeline.pipeline.transform:link_editions_to_works
	openlibrary_pipeline.catalog:editions_clean --> openlibrary_pipeline.pipeline.transform:link_editions_to_works
	openlibrary_pipeline.catalog:works_clean --> openlibrary_pipeline.pipeline.transform:link_editions_to_works
	openlibrary_pipeline.pipeline.transform:link_editions_to_works --> openlibrary_pipeline.catalog:edition_work
	openlibrary_pipeline.catalog:duckdb --> openlibrary_pipeline.pipeline.transform:link_works_to_authors
	openlibrary_pipeline.catalog:works_raw --> openlibrary_pipeline.pipeline.transform:link_works_to_authors
	openlibrary_pipeline.catalog:works_clean --> openlibrary_pipeline.pipeline.transform:link_works_to_authors
	openlibrary_pipeline.catalog:authors_clean --> openlibrary_pipeline.pipeline.transform:link_works_to_authors
	openlibrary_pipeline.pipeline.transform:link_works_to_authors --> openlibrary_pipeline.catalog:work_author
	openlibrary_pipeline.catalog:duckdb --> openlibrary_pipeline.pipeline.transform:build_unified_library
	openlibrary_pipeline.catalog:edition_work --> openlibrary_pipeline.pipeline.transform:build_unified_library
	openlibrary_pipeline.catalog:work_author --> openlibrary_pipeline.pipeline.transform:build_unified_library
	openlibrary_pipeline.catalog:editions_clean --> openlibrary_pipeline.pipeline.transform:build_unified_library
	openlibrary_pipeline.catalog:works_clean --> openlibrary_pipeline.pipeline.transform:build_unified_library
	openlibrary_pipeline.catalog:authors_clean --> openlibrary_pipeline.pipeline.transform:build_unified_library
	openlibrary_pipeline.pipeline.transform:build_unified_library --> openlibrary_pipeline.catalog:unified_library
	openlibrary_pipeline.catalog:unified_library --> openlibrary_pipeline.pipeline.export:assign_decade
	openlibrary_pipeline.pipeline.export:assign_decade --> openlibrary_pipeline.catalog:library_by_decade
	openlibrary_pipeline.catalog:library_by_decade --> openlibrary_pipeline.pipeline.export:partition_by_decade
	openlibrary_pipeline.pipeline.export:partition_by_decade --> openlibrary_pipeline.catalog:decade_partitions
	openlibrary_pipeline.catalog:unified_library --> openlibrary_pipeline.pipeline.export:export_unified
	openlibrary_pipeline.pipeline.export:export_unified --> openlibrary_pipeline.catalog:unified_parquet
	openlibrary_pipeline.catalog:decade_partitions --> openlibrary_pipeline.pipeline.publish:publish_partitions
	openlibrary_pipeline.pipeline.publish:publish_partitions --> openlibrary_pipeline.catalog:hf_dataset
	openlibrary_pipeline.catalog:editions_jsonl --> openlibrary_pipeline.pipeline.quality:editions_null_rates
	openlibrary_pipeline.catalog:sample_size --> openlibrary_pipeline.pipeline.quality:editions_null_rates
	openlibrary_pipeline.pipeline.quality:editions_null_rates --> openlibrary_pipeline.catalog:editions_null_report
	openlibrary_pipeline.catalog:authors_jsonl --> openlibrary_pipeline.pipeline.quality:authors_null_rates
	openlibrary_pipeline.catalog:sample_size --> openlibrary_pipeline.pipeline.quality:authors_null_rates
	openlibrary_pipeline.pipeline.quality:authors_null_rates --> openlibrary_pipeline.catalog:authors_null_report
	openlibrary_pipeline.catalog:authors_jsonl --> openlibrary_pipeline.pipeline.quality:key_integrity
	openlibrary_pipeline.catalog:works_jsonl --> openlibrary_pipeline.pipeline.quality:key_integrity
	openlibrary_pipeline.catalog:editions_jsonl --> openlibrary_pipeline.pipeline.quality:key_integrity
	openlibrary_pipeline.catalog:sample_size --> openlibrary_pipeline.pipeline.quality:key_integrity
	openlibrary_pipeline.pipeline.quality:key_integrity --> openlibrary_pipeline.catalog:key_integrity_report
	openlibrary_pipeline.catalog:works_jsonl --> openlibrary_pipeline.pipeline.quality:works_null_rates
	openlibrary_pipeline.catalog:sample_size --> openlibrary_pipeline.pipeline.quality:works_null_rates
	openlibrary_pipeline.pipeline.quality:works_null_rates --> openlibrary_pipeline.catalog:works_null_report

	openlibrary_pipeline.pipeline.extract:extract_editions@{shape: rounded, label: "extract_editions"}
	openlibrary_pipeline.pipeline.extract:extract_works@{shape: rounded, label: "extract_works"}
	openlibrary_pipeline.pipeline.extract:extract_authors@{shape: rounded, label: "extract_authors"}
	openlibrary_pipeline.pipeline.transform:load_editions@{shape: rounded, label: "load_editions"}
	openlibrary_pipeline.pipeline.transform:load_works@{shape: rounded, label: "load_works"}
	openlibrary_pipeline.pipeline.transform:load_authors@{shape: rounded, label: "load_authors"}
	openlibrary_pipeline.pipeline.transform:clean_editions@{shape: rounded, label: "clean_editions"}
	openlibrary_pipeline.pipeline.transform:clean_works@{shape: rounded, label: "clean_works"}
	openlibrary_pipeline.pipeline.transform:clean_authors@{shape: rounded, label: "clean_authors"}
	openlibrary_pipeline.pipeline.transform:link_editions_to_works@{shape: rounded, label: "link_editions_to_works"}
	openlibrary_pipeline.pipeline.transform:link_works_to_authors@{shape: rounded, label: "link_works_to_authors"}
	openlibrary_pipeline.pipeline.transform:build_unified_library@{shape: rounded, label: "build_unified_library"}
	openlibrary_pipeline.catalog:authors_clean@{shape: rect, label: "authors_clean"}
	openlibrary_pipeline.catalog:authors_raw@{shape: rect, label: "authors_raw"}
	openlibrary_pipeline.catalog:edition_work@{shape: rect, label: "edition_work"}
	openlibrary_pipeline.catalog:editions_clean@{shape: rect, label: "editions_clean"}
	openlibrary_pipeline.catalog:editions_raw@{shape: rect, label: "editions_raw"}
	openlibrary_pipeline.catalog:work_author@{shape: rect, label: "work_author"}
	openlibrary_pipeline.catalog:works_clean@{shape: rect, label: "works_clean"}
	openlibrary_pipeline.catalog:works_raw@{shape: rect, label: "works_raw"}
	openlibrary_pipeline.pipeline.export:assign_decade@{shape: rounded, label: "assign_decade"}
	openlibrary_pipeline.pipeline.export:partition_by_decade@{shape: rounded, label: "partition_by_decade"}
	openlibrary_pipeline.pipeline.export:export_unified@{shape: rounded, label: "export_unified"}
	openlibrary_pipeline.catalog:library_by_decade@{shape: rect, label: "library_by_decade"}
	openlibrary_pipeline.pipeline.publish:publish_partitions@{shape: rounded, label: "publish_partitions"}
	openlibrary_pipeline.pipeline.quality:editions_null_rates@{shape: rounded, label: "editions_null_rates"}
	openlibrary_pipeline.pipeline.quality:authors_null_rates@{shape: rounded, label: "authors_null_rates"}
	openlibrary_pipeline.pipeline.quality:key_integrity@{shape: rounded, label: "key_integrity"}
	openlibrary_pipeline.pipeline.quality:works_null_rates@{shape: rounded, label: "works_null_rates"}
	openlibrary_pipeline.catalog:authors_dump@{shape: rect, label: "authors_dump"}
	openlibrary_pipeline.catalog:authors_jsonl@{shape: rect, label: "authors_jsonl"}
	openlibrary_pipeline.catalog:authors_null_report@{shape: rect, label: "authors_null_report"}
	openlibrary_pipeline.catalog:decade_partitions@{shape: rect, label: "decade_partitions"}
	openlibrary_pipeline.catalog:duckdb@{shape: rect, label: "duckdb"}
	openlibrary_pipeline.catalog:editions_dump@{shape: rect, label: "editions_dump"}
	openlibrary_pipeline.catalog:editions_jsonl@{shape: rect, label: "editions_jsonl"}
	openlibrary_pipeline.catalog:editions_null_report@{shape: rect, label: "editions_null_report"}
	openlibrary_pipeline.catalog:hf_dataset@{shape: rect, label: "hf_dataset"}
	openlibrary_pipeline.catalog:key_integrity_report@{shape: rect, label: "key_integrity_report"}
	openlibrary_pipeline.catalog:sample_size@{shape: rect, label: "sample_size"}
	openlibrary_pipeline.catalog:unified_library@{shape: rect, label: "unified_library"}
	openlibrary_pipeline.catalog:unified_parquet@{shape: rect, label: "unified_parquet"}
	openlibrary_pipeline.catalog:works_dump@{shape: rect, label: "works_dump"}
	openlibrary_pipeline.catalog:works_jsonl@{shape: rect, label: "works_jsonl"}
	openlibrary_pipeline.catalog:works_null_report@{shape: rect, label: "works_null_report"}

	class node_type,openlibrary_pipeline.pipeline.extract:extract_editions,openlibrary_pipeline.pipeline.extract:extract_works,openlibrary_pipeline.pipeline.extract:extract_authors,openlibrary_pipeline.pipeline.transform:load_editions,openlibrary_pipeline.pipeline.transform:load_works,openlibrary_pipeline.pipeline.transform:load_authors,openlibrary_pipeline.pipeline.transform:clean_editions,openlibrary_pipeline.pipeline.transform:clean_works,openlibrary_pipeline.pipeline.transform:clean_authors,openlibrary_pipeline.pipeline.transform:link_editions_to_works,openlibrary_pipeline.pipeline.transform:link_works_to_authors,openlibrary_pipeline.pipeline.transform:build_unified_library,openlibrary_pipeline.pipeline.export:assign_decade,openlibrary_pipeline.pipeline.export:partition_by_decade,openlibrary_pipeline.pipeline.export:export_unified,openlibrary_pipeline.pipeline.publish:publish_partitions,openlibrary_pipeline.pipeline.quality:editions_null_rates,openlibrary_pipeline.pipeline.quality:authors_null_rates,openlibrary_pipeline.pipeline.quality:key_integrity,openlibrary_pipeline.pipeline.quality:works_null_rates node
	class io_type_0,openlibrary_pipeline.catalog:authors_null_report,openlibrary_pipeline.catalog:editions_null_report,openlibrary_pipeline.catalog:key_integrity_report,openlibrary_pipeline.catalog:works_null_report io0
	class io_type_1,openlibrary_pipeline.catalog:duckdb io1
	class io_type_2,openlibrary_pipeline.catalog:authors_clean,openlibrary_pipeline.catalog:authors_raw,openlibrary_pipeline.catalog:edition_work,openlibrary_pipeline.catalog:editions_clean,openlibrary_pipeline.catalog:editions_raw,openlibrary_pipeline.catalog:work_author,openlibrary_pipeline.catalog:works_clean,openlibrary_pipeline.catalog:works_raw,openlibrary_pipeline.catalog:library_by_decade,openlibrary_pipeline.catalog:unified_library io2
	class io_type_3,openlibrary_pipeline.catalog:hf_dataset io3
	class io_type_4,openlibrary_pipeline.catalog:sample_size io4
	class io_type_5,openlibrary_pipeline.catalog:authors_jsonl,openlibrary_pipeline.catalog:editions_jsonl,openlibrary_pipeline.catalog:works_jsonl io5
	class io_type_6,openlibrary_pipeline.catalog:authors_dump,openlibrary_pipeline.catalog:editions_dump,openlibrary_pipeline.catalog:works_dump io6
	class io_type_7,openlibrary_pipeline.catalog:decade_partitions io7
	class io_type_8,openlibrary_pipeline.catalog:unified_parquet io8
	classDef node fill:#008AD7,color:#FFF
	classDef io fill:#FFD43B
	classDef io0 fill:#66c2a5
	classDef io1 fill:#fc8d62
	classDef io2 fill:#8da0cb
	classDef io3 fill:#e78ac3
	classDef io4 fill:#a6d854
	classDef io5 fill:#ffd92f
	classDef io6 fill:#e5c494
	classDef io7 fill:#b3b3b3
	classDef io8 fill:#ff69b4

```
