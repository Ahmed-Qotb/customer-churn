"""Streamlit dashboard: overview, live stream, lookup, what-if, predictions.

Run with:  streamlit run ui/streamlit_app.py
Needs the API running:  uvicorn telecom_customer_churn.api.main:app --port 8000
"""

import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui.api_client import ApiClient
from ui.components import (
    as_percentage,
    build_customer_payload,
    ordered_counts,
    risk_badge,
)

DEFAULT_API = os.getenv("API_URL", "http://127.0.0.1:8000")

# --- page setup -------------------------------------------------------------

st.set_page_config(page_title="Telecom Churn Platform", layout="wide")

with st.sidebar:
    st.header("Connection")
    api_url = st.text_input("API URL", DEFAULT_API)
    st.caption("Start the API with `uvicorn telecom_customer_churn.api.main:app`")

try:
    health = ApiClient(api_url).health()
    if health["status"] == "ok":
        st.sidebar.success(f"API ready · model {health['model_version']}")
    else:
        st.sidebar.warning(
            f"Degraded · model {health['model_status']} · "
            f"database {health['database_status']}"
        )
        if health.get("detail"):
            st.sidebar.caption(health["detail"])
except Exception as error:  # noqa: BLE001 - the sidebar is the error surface
    st.sidebar.error(f"API unreachable: {error}")

st.title("Telecom Churn | Hybrid Data Pipeline")
st.caption("Batch: PySpark + dbt. Live: Kafka + Spark Streaming. Model: scikit-learn.")


# --- overview ---------------------------------------------------------------


@st.cache_data(ttl=10)
def _summary(url: str) -> dict:
    return ApiClient(url).summary()


@st.cache_data(ttl=10)
def _model_info(url: str) -> dict:
    return ApiClient(url).model_info()


@st.fragment(run_every="15s")
def overview_panel(url: str) -> None:
    try:
        summary = _summary(url)
        counts = dict(ordered_counts(summary))

        tiles = st.columns(4)
        tiles[0].metric("Customers scored", f"{summary['total_scored']:,}")
        tiles[1].metric(risk_badge("High"), f"{counts['High']:,}")
        tiles[2].metric(risk_badge("Medium"), f"{counts['Medium']:,}")
        tiles[3].metric(risk_badge("Low"), f"{counts['Low']:,}")

        if summary["total_scored"]:
            st.bar_chart(
                {"customers": counts}, x_label="risk band", y_label="customers"
            )
        st.caption(f"Snapshot {summary['snapshot_date']} · refreshed every 15s")
    except Exception as error:  # noqa: BLE001
        st.warning(f"Summary unavailable: {error}")

    st.divider()
    st.subheader("Model")
    try:
        info = _model_info(url)
        left, right = st.columns(2)
        left.write(f"**Version** `{info['model_version']}`")
        left.write(f"**Trained** {info['trained_at']}")
        left.write(f"**Rows** {info['training_rows']:,}")
        right.write(f"**Threshold** {info['decision_threshold']}")
        for name, value in info["metrics"].items():
            right.write(f"**{name}** {value}")
    except Exception as error:  # noqa: BLE001
        st.warning(f"Model info unavailable: {error}")


# --- live stream ------------------------------------------------------------


@st.fragment(run_every="5s")
def live_panel(url: str) -> None:
    client = ApiClient(url)
    try:
        stats = client.live_stats()
    except Exception as error:  # noqa: BLE001
        st.warning(f"Live stats unavailable: {error}")
        return

    tiles = st.columns(4)
    tiles[0].metric("Events received", f"{stats['events']:,}")
    tiles[1].metric("Scored", f"{stats['scored']:,}")
    tiles[2].metric("Waiting", f"{stats['pending']:,}")
    tiles[3].metric("Live predictions", f"{stats['live_predictions']:,}")

    if stats["events"]:
        progress = stats["scored"] / stats["events"]
        st.progress(progress, text=f"{progress:.0%} of received events scored")

    if stats.get("last_event_at"):
        st.caption(f"Last event {stats['last_event_at']} · refreshing every 5s")

    st.subheader("Incoming records")
    controls = st.columns([1, 1, 2])
    rows = controls[0].slider("Rows", 10, 200, 25, 5)
    customer = controls[1].number_input(
        "Customer", min_value=0, value=0, step=1, help="0 shows every customer"
    )

    try:
        events = client.live_events(rows, customer_id=customer or None)
    except Exception as error:  # noqa: BLE001
        st.warning(f"Events unavailable: {error}")
        return

    if events:
        st.dataframe(
            [
                {
                    "received": row["created_at"][11:19],
                    "event": row["event_id"],
                    "customer": row["customer_id"],
                    "date": row["activity_date"],
                    "minutes": row["usage_minutes"],
                    "GB": row["data_gb"],
                    "support": row["support_call"],
                    "late": row["late_payment"],
                }
                for row in events
            ],
            width="stretch",
            hide_index=True,
        )
        st.caption(
            f"Showing the {len(events)} most recent of {stats['events']:,} stored events."
        )
    else:
        st.info(
            "No events yet. Start the live stack with "
            "`docker compose --profile live up -d`."
        )


# --- customer lookup --------------------------------------------------------


@st.cache_data(ttl=10)
def _customer_risk(url: str, customer_id: int) -> dict | None:
    return ApiClient(url).customer_risk(customer_id)


def lookup_panel(url: str) -> None:
    st.subheader("Look up a stored prediction")
    customer_id = st.number_input("Customer ID", min_value=1, value=27, step=1)

    if st.button("Look up"):
        try:
            row = _customer_risk(url, int(customer_id))
        except Exception as error:  # noqa: BLE001
            st.error(f"Lookup failed: {error}")
        else:
            if row is None:
                st.info("No prediction stored for this customer yet.")
            else:
                left, right = st.columns(2)
                left.metric(
                    "Churn probability", as_percentage(row["churn_probability"])
                )
                right.metric("Risk band", risk_badge(row["risk_level"]))
                st.caption(
                    f"Snapshot {row['snapshot_date']} · model {row['model_version']}"
                )


# --- what-if ----------------------------------------------------------------


def whatif_panel(url: str) -> None:
    st.subheader("Score a hypothetical customer")
    st.caption(
        "All 15 model features are shown. The last three are derived values that "
        "the batch pipeline normally computes, so the defaults are illustrative."
    )

    with st.form("whatif"):
        first, second, third = st.columns(3)

        region = first.selectbox("Region", ["Cairo", "Alex", "Delta", "UpperEgypt"])
        plan_type = second.selectbox("Plan", ["Basic", "Plus", "Premium"])
        contract_type = third.selectbox("Contract", ["Monthly", "Annual"])

        age = first.number_input("Age", 18, 100, 35)
        tenure_months = second.number_input("Tenure (months)", 0, 120, 12)
        monthly_fee = third.number_input("Monthly fee", 1.0, 1000.0, 250.0)

        autopay = first.selectbox(
            "Auto-pay", [1, 0], format_func=lambda v: "Yes" if v else "No"
        )
        avg_daily_minutes = second.number_input("Avg daily minutes", 0.0, 1000.0, 55.0)
        avg_daily_data_gb = third.number_input("Avg daily data (GB)", 0.0, 100.0, 1.5)

        support_calls = first.number_input("Support calls", 0, 100, 1)
        late_payments = second.number_input("Late payments", 0, 100, 0)
        days_since_last_activity = third.number_input(
            "Days since last activity", 0, 365, 2
        )

        active_days = first.number_input("Active days (derived)", 0, 365, 7)
        total_minutes = second.number_input(
            "Total minutes (derived)", 0.0, 100000.0, 400.0
        )
        total_data_gb = third.number_input(
            "Total data GB (derived)", 0.0, 10000.0, 10.0
        )

        submitted = st.form_submit_button("Predict churn")

    if submitted:
        payload = build_customer_payload(
            {
                "region": region,
                "plan_type": plan_type,
                "contract_type": contract_type,
                "age": age,
                "tenure_months": tenure_months,
                "monthly_fee": monthly_fee,
                "autopay": autopay,
                "avg_daily_minutes": avg_daily_minutes,
                "avg_daily_data_gb": avg_daily_data_gb,
                "support_calls": support_calls,
                "late_payments": late_payments,
                "days_since_last_activity": days_since_last_activity,
                "active_days": active_days,
                "total_minutes": total_minutes,
                "total_data_gb": total_data_gb,
            }
        )
        try:
            result = ApiClient(url).predict(payload)
        except Exception as error:  # noqa: BLE001
            st.error(f"Prediction failed: {error}")
        else:
            left, middle, right = st.columns(3)
            left.metric("Churn probability", as_percentage(result["churn_probability"]))
            middle.metric("Risk band", risk_badge(result["risk_level"]))
            right.metric("Flagged", "Yes" if result["prediction"] else "No")


# --- predictions table ------------------------------------------------------


def predictions_panel(url: str) -> None:
    st.subheader("Highest-risk customers")
    limit = st.slider("Rows", min_value=5, max_value=100, value=20, step=5)
    try:
        rows = ApiClient(url).recent(limit)
    except Exception as error:  # noqa: BLE001
        st.warning(f"Predictions unavailable: {error}")
        return

    if rows:
        st.dataframe(
            [
                {
                    "customer": row["customer_id"],
                    "probability": as_percentage(row["churn_probability"]),
                    "risk": risk_badge(row["risk_level"]),
                    "snapshot": row["snapshot_date"],
                }
                for row in rows
            ],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No predictions stored yet. Run the scoring step first.")


# --- layout -----------------------------------------------------------------

overview_tab, live_tab, lookup_tab, whatif_tab, table_tab = st.tabs(
    ["Overview", "Live", "Customer lookup", "What-if", "Predictions"]
)

with overview_tab:
    overview_panel(api_url)

with live_tab:
    live_panel(api_url)

with lookup_tab:
    lookup_panel(api_url)

with whatif_tab:
    whatif_panel(api_url)

with table_tab:
    predictions_panel(api_url)
