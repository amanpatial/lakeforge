"""Streamlit dashboard over the Data API (Phase 9).

Run (in the dashboard container):
    streamlit run data_platform/dashboard/app.py --server.port 8501

It fetches from the FastAPI serving layer (Phase 8) and visualizes Gold marts +
the streamed clickstream. Point it at the API with API_BASE_URL.
"""

from __future__ import annotations

import os

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

API_BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8000")

st.set_page_config(page_title="Knowledge Assistant — Analytics", page_icon="📊", layout="wide")


@st.cache_data(ttl=30)
def api_get(path: str) -> list | dict:
    """GET a path from the API; cached briefly so the UI feels snappy."""
    resp = requests.get(f"{API_BASE_URL}{path}", timeout=10)
    resp.raise_for_status()
    return resp.json()


def main() -> None:
    st.title("📊 Knowledge Assistant — Analytics Dashboard")
    st.caption(f"Reads the Gold marts + streaming Bronze via the Data API ({API_BASE_URL}).")

    # ---- Connectivity guard ------------------------------------------------ #
    try:
        health = api_get("/health")
    except Exception as exc:  # noqa: BLE001 - surface any connectivity issue in the UI
        st.error(f"Cannot reach the API at {API_BASE_URL}: {exc}")
        st.info("Start it with `./scripts/dev-setup.sh api` (and build Gold/Bronze first).")
        return
    if not health.get("tables_reachable"):
        st.warning("API is up but Gold tables aren't reachable yet. Build them (Phases 6–7).")

    revenue = pd.DataFrame(api_get("/analytics/revenue-by-category"))
    top = pd.DataFrame(api_get("/analytics/top-products?limit=10"))
    funnel = pd.DataFrame(api_get("/analytics/funnel"))

    # ---- KPI row ----------------------------------------------------------- #
    total_revenue = float(revenue["revenue"].sum()) if not revenue.empty else 0.0
    total_units = int(revenue["units"].sum()) if not revenue.empty else 0
    total_events = int(funnel["events"].sum()) if not funnel.empty else 0
    purchases = (
        int(funnel.loc[funnel["event_type"] == "purchase", "events"].sum())
        if not funnel.empty
        else 0
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total revenue", f"${total_revenue:,.0f}")
    c2.metric("Units sold", f"{total_units:,}")
    c3.metric("Clickstream events", f"{total_events:,}")
    c4.metric("Purchases (events)", f"{purchases:,}")

    st.divider()

    # ---- Revenue by category + top products -------------------------------- #
    left, right = st.columns(2)
    with left:
        st.subheader("Revenue by category")
        if not revenue.empty:
            fig = px.bar(
                revenue, x="category", y="revenue", color="category", text_auto=".2s"
            )
            fig.update_layout(showlegend=False, height=380)
            st.plotly_chart(fig, use_container_width=True)
    with right:
        st.subheader("Top products by revenue")
        if not top.empty:
            fig = px.bar(
                top.sort_values("revenue"),
                x="revenue",
                y="product_name",
                color="category",
                orientation="h",
            )
            fig.update_layout(height=380, yaxis_title="")
            st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # ---- Clickstream funnel + recent events -------------------------------- #
    fl, fr = st.columns([1, 1])
    with fl:
        st.subheader("Clickstream funnel")
        if not funnel.empty:
            fig = px.funnel(funnel, x="events", y="event_type")
            fig.update_layout(height=380)
            st.plotly_chart(fig, use_container_width=True)
    with fr:
        st.subheader("Recent events (streaming Bronze)")
        try:
            recent = pd.DataFrame(api_get("/clickstream/recent?limit=15"))
            if not recent.empty:
                st.dataframe(
                    recent[["event_ts", "event_type", "user_id", "product_id", "device"]],
                    use_container_width=True,
                    height=380,
                )
        except Exception as exc:  # noqa: BLE001
            st.info(f"No streaming data yet ({exc}). Run the Phase 7 producer + stream job.")

    st.divider()
    st.caption("Data API → PyIceberg + DuckDB → Iceberg lakehouse (Gold + Bronze).")


if __name__ == "__main__":
    main()
else:
    # `streamlit run` executes the module top-to-bottom without __main__.
    main()
