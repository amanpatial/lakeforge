"""Processing helpers shared by Spark jobs.

Only PURE, stdlib-only helpers live here (path builders, config dicts) so they
can be unit-tested in the lean dev venv WITHOUT installing PySpark/Java, and
imported inside the Spark container via PYTHONPATH without pulling heavy deps.
"""
