"""Deterministic generators for FILE and MOCK-API data sources (Phase 2).

Real platforms ingest far more than databases: flat files dropped by partners
(CSV), API responses (JSON), documents (PDF), and system exports (GitHub, Jira).
Phase 2 fabricates a representative set, deterministically, so we can land them
in the raw zone and (later) process them.

Everything here is PURE file generation into a target directory - no object
store, no database. That keeps it unit-testable and reusable.
"""

from __future__ import annotations

import csv
import io
import json
import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# Metadata describing each generated file's logical origin. The landing
# pipeline uses source_system/dataset to build object-storage paths.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GeneratedFile:
    path: Path
    source_system: str  # e.g. "files", "currency_api", "github"
    dataset: str  # e.g. "marketing_campaigns", "currency_rates"
    file_type: str  # csv | json | pdf


CATEGORIES = ["Electronics", "Books", "Home", "Clothing", "Toys", "Sports"]
CHANNELS = ["email", "search", "social", "display", "affiliate"]
CURRENCIES = ["EUR", "GBP", "INR", "JPY", "CAD"]
JIRA_STATUSES = ["To Do", "In Progress", "In Review", "Done"]
JIRA_TYPES = ["Bug", "Story", "Task", "Epic"]


def generate_all(output_dir: str | Path, seed: int = 42) -> list[GeneratedFile]:
    """Generate every file source under `output_dir`, return their metadata."""
    output_dir = Path(output_dir)
    rng = random.Random(seed)
    files: list[GeneratedFile] = []
    files.append(_marketing_campaigns_csv(output_dir, rng))
    files.append(_currency_rates_json(output_dir, rng))
    files.append(_weather_json(output_dir, rng))
    files.append(_github_commits_json(output_dir, rng))
    files.append(_jira_issues_json(output_dir, rng))
    files.append(_company_handbook_pdf(output_dir))
    return files


def _write(output_dir: Path, rel: str, data: bytes) -> Path:
    path = output_dir / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


# ---- CSV: marketing campaigns (a partner-dropped flat file) ---------------


def _marketing_campaigns_csv(output_dir: Path, rng: random.Random) -> GeneratedFile:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["campaign_id", "channel", "category", "budget_usd", "start_date", "clicks"])
    start = date(2024, 1, 1)
    for campaign_id in range(1, 51):
        writer.writerow(
            [
                campaign_id,
                rng.choice(CHANNELS),
                rng.choice(CATEGORIES),
                rng.randint(500, 20_000),
                (start + timedelta(days=rng.randint(0, 300))).isoformat(),
                rng.randint(50, 50_000),
            ]
        )
    path = _write(output_dir, "csv/marketing_campaigns.csv", buffer.getvalue().encode("utf-8"))
    return GeneratedFile(path, "files", "marketing_campaigns", "csv")


# ---- JSON: mock currency API response -------------------------------------


def _currency_rates_json(output_dir: Path, rng: random.Random) -> GeneratedFile:
    payload = {
        "base": "USD",
        "date": "2025-01-01",
        "rates": {cur: round(rng.uniform(0.5, 150.0), 4) for cur in CURRENCIES},
    }
    data = json.dumps(payload, indent=2).encode("utf-8")
    path = _write(output_dir, "json/currency_rates.json", data)
    return GeneratedFile(path, "currency_api", "currency_rates", "json")


# ---- JSON: mock weather API response --------------------------------------


def _weather_json(output_dir: Path, rng: random.Random) -> GeneratedFile:
    cities = ["London", "New York", "Tokyo", "Mumbai", "Berlin"]
    records = []
    for city in cities:
        for day_offset in range(7):
            records.append(
                {
                    "city": city,
                    "date": (date(2025, 1, 1) + timedelta(days=day_offset)).isoformat(),
                    "temp_c": round(rng.uniform(-5, 35), 1),
                    "humidity_pct": rng.randint(20, 95),
                    "condition": rng.choice(["Sunny", "Cloudy", "Rain", "Snow", "Windy"]),
                }
            )
    data = json.dumps({"provider": "mock-weather", "observations": records}, indent=2).encode()
    path = _write(output_dir, "json/weather.json", data)
    return GeneratedFile(path, "weather_api", "weather", "json")


# ---- JSON: mock GitHub commits --------------------------------------------


def _github_commits_json(output_dir: Path, rng: random.Random) -> GeneratedFile:
    authors = ["alice", "bob", "carol", "dave", "erin"]
    messages = [
        "Fix null pointer in order service",
        "Add pagination to products API",
        "Refactor payment gateway client",
        "Bump dependencies",
        "Improve test coverage for cart",
        "Handle currency rounding edge case",
    ]
    base_ts = datetime(2025, 1, 1, tzinfo=timezone.utc)
    commits = []
    for _ in range(60):
        commits.append(
            {
                "sha": f"{rng.getrandbits(160):040x}",
                "author": rng.choice(authors),
                "message": rng.choice(messages),
                "committed_at": (base_ts - timedelta(hours=rng.randint(0, 24 * 90))).isoformat(),
                "additions": rng.randint(1, 400),
                "deletions": rng.randint(0, 200),
            }
        )
    data = json.dumps({"repo": "acme/shop", "commits": commits}, indent=2).encode("utf-8")
    path = _write(output_dir, "json/github_commits.json", data)
    return GeneratedFile(path, "github", "commits", "json")


# ---- JSON: mock Jira issues -----------------------------------------------


def _jira_issues_json(output_dir: Path, rng: random.Random) -> GeneratedFile:
    assignees = ["alice", "bob", "carol", "dave", "erin"]
    summaries = [
        "Checkout fails for INR currency",
        "Add weather widget to homepage",
        "Investigate slow product search",
        "Update marketing attribution model",
        "Migrate order events to Kafka",
        "Document raw data retention policy",
    ]
    base_ts = datetime(2025, 1, 1, tzinfo=timezone.utc)
    issues = []
    for i in range(1, 41):
        issues.append(
            {
                "key": f"SHOP-{i}",
                "type": rng.choice(JIRA_TYPES),
                "summary": rng.choice(summaries),
                "status": rng.choice(JIRA_STATUSES),
                "assignee": rng.choice(assignees),
                "story_points": rng.choice([1, 2, 3, 5, 8]),
                "created_at": (base_ts - timedelta(days=rng.randint(0, 180))).isoformat(),
            }
        )
    data = json.dumps({"project": "SHOP", "issues": issues}, indent=2).encode("utf-8")
    path = _write(output_dir, "json/jira_issues.json", data)
    return GeneratedFile(path, "jira", "issues", "json")


# ---- PDF: an unstructured document (fuel for RAG in Phase 10) --------------

HANDBOOK_SECTIONS = [
    (
        "Data Retention Policy",
        "Raw data landed in the lake is immutable and retained for seven years. "
        "Cleaned (Silver) and business (Gold) datasets are rebuilt from raw and "
        "may be regenerated at any time. Deletion requests are honored within 30 days.",
    ),
    (
        "Order Fulfilment",
        "Orders progress through the states PLACED, PAID, SHIPPED, DELIVERED, and "
        "CANCELLED. Payment must be captured before shipment. Cancellations after "
        "shipment are handled as returns.",
    ),
    (
        "Currency Handling",
        "All monetary amounts are stored in their original transaction currency. "
        "Reporting converts to USD using the daily rate from the currency service. "
        "Rounding uses banker's rounding to two decimal places.",
    ),
    (
        "Support SLAs",
        "Priority-1 incidents are acknowledged within 15 minutes and resolved within "
        "4 hours. Standard support tickets are answered within one business day.",
    ),
]


def _company_handbook_pdf(output_dir: Path) -> GeneratedFile:
    # Imported lazily so the rest of the module works even if fpdf isn't present.
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 12, "Acme Shop - Company Handbook", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(4)
    for title, body in HANDBOOK_SECTIONS:
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 10, title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(0, 7, body)
        pdf.ln(3)
    # fpdf2 returns a bytearray; normalize to bytes for the object store.
    data = bytes(pdf.output())
    path = _write(output_dir, "pdf/company_handbook.pdf", data)
    return GeneratedFile(path, "files", "company_handbook", "pdf")
