"""Streamlit analytics dashboard (Phase 9).

A thin visualization layer that consumes the Phase 8 FastAPI and renders KPIs and
charts. It holds NO query logic of its own - it depends only on the API contract,
which is exactly how a real BI/app tier should relate to a serving layer.
"""
