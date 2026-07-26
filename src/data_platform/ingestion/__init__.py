"""Ingestion: moving data from source systems into the lake's raw zone.

Phase 2 implements the first pipeline step - Extract -> Store Raw. The raw zone
is an immutable, faithful copy of source data, organized by source and ingestion
date. Nothing here cleans or transforms data; that is the job of later layers.
"""
