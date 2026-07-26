"""Unit tests for the file/mock-API source generators (no DB, no object store)."""

from __future__ import annotations

import json

import pytest

from data_platform.sources.files import generate_all

pytestmark = pytest.mark.unit


def test_generates_all_expected_sources(tmp_path) -> None:
    files = generate_all(tmp_path, seed=42)
    datasets = {f.dataset for f in files}
    assert datasets == {
        "marketing_campaigns",
        "currency_rates",
        "weather",
        "commits",
        "issues",
        "company_handbook",
    }
    # Every declared file actually exists on disk and is non-empty.
    for f in files:
        assert f.path.exists()
        assert f.path.stat().st_size > 0


def test_file_types_are_correct(tmp_path) -> None:
    files = {f.dataset: f for f in generate_all(tmp_path, seed=42)}
    assert files["marketing_campaigns"].file_type == "csv"
    assert files["currency_rates"].file_type == "json"
    assert files["company_handbook"].file_type == "pdf"


def test_json_sources_are_valid_json(tmp_path) -> None:
    files = {f.dataset: f for f in generate_all(tmp_path, seed=42)}
    for dataset in ("currency_rates", "weather", "commits", "issues"):
        payload = json.loads(files[dataset].path.read_text())
        assert payload  # non-empty structure


def test_pdf_has_pdf_magic_bytes(tmp_path) -> None:
    files = {f.dataset: f for f in generate_all(tmp_path, seed=42)}
    assert files["company_handbook"].path.read_bytes().startswith(b"%PDF")


def test_generation_is_deterministic(tmp_path) -> None:
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    files_a = generate_all(dir_a, seed=99)
    files_b = generate_all(dir_b, seed=99)
    for fa, fb in zip(files_a, files_b):
        # PDF embeds no timestamp here, so bytes are identical for a fixed seed.
        assert fa.path.read_bytes() == fb.path.read_bytes(), fa.dataset
