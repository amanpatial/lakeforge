# =============================================================================
# Dashboard image (Phase 9): Streamlit analytics UI over the Data API.
# =============================================================================
# The dashboard holds no query logic - it calls the FastAPI serving layer and
# renders charts. Small, pure-python image.
# =============================================================================
FROM python:3.11-slim

WORKDIR /opt/app

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir -e ".[dashboard]"

EXPOSE 8501

CMD ["streamlit", "run", "src/data_platform/dashboard/app.py", \
     "--server.port", "8501", "--server.address", "0.0.0.0", \
     "--server.headless", "true", "--browser.gatherUsageStats", "false"]
