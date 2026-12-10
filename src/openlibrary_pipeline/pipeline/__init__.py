"""The Open Library ETL pipeline as ordeq nodes, one module per stage:

extract -> quality -> transform -> export -> publish

Run everything except publishing with `openlibrary-pipeline all`, a single stage with
`openlibrary-pipeline transform`, or any module or node with the ordeq CLI, e.g.
`ordeq run openlibrary_pipeline.pipeline.transform`.
"""
