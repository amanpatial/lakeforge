# =============================================================================
# Custom Airflow image for the data platform.
# =============================================================================
# WHY a custom image (vs. _PIP_ADDITIONAL_REQUIREMENTS at runtime):
#   * Reproducible, baked-in dependencies - the image is the artifact.
#   * Faster container start (no pip install on every boot).
#   * This mirrors production, where you ship a versioned Airflow image.
#
# We pin an exact Airflow + Python version for reproducibility.
# =============================================================================
FROM apache/airflow:2.10.5-python3.11

# Install our extra runtime libraries as the (unprivileged) airflow user.
COPY docker/airflow-requirements.txt /tmp/airflow-requirements.txt
RUN pip install --no-cache-dir -r /tmp/airflow-requirements.txt
