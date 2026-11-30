"""Pure presentation helpers.

No Streamlit imports here, so the logic can be unit tested without launching a
server or a browser.
"""

from telecom_customer_churn.core.constants import FEATURES

RISK_ORDER = ("Low", "Medium", "High")

_RISK_ICON = {"Low": "🟢", "Medium": "🟠", "High": "🔴"}


def risk_badge(level: str) -> str:
    """Turn a risk band into a label with a colour dot."""
    return f"{_RISK_ICON.get(level, '⚪')} {level}"


def as_percentage(value: float) -> str:
    return f"{value * 100:.1f}%"


def counts_from_summary(summary: dict) -> dict[str, int]:
    """Flatten the API's risk_counts list into a lookup for tiles."""
    return {
        item["risk_level"]: item["customers"] for item in summary.get("risk_counts", [])
    }


def ordered_counts(summary: dict) -> list[tuple[str, int]]:
    """Counts in Low, Medium, High order, missing bands filled with zero."""
    counts = counts_from_summary(summary)
    return [(level, counts.get(level, 0)) for level in RISK_ORDER]


def build_customer_payload(values: dict) -> dict:
    """Keep only the columns the model expects, in contract order.

    Guards the form against silently sending an extra field or dropping one.
    """
    missing = [name for name in FEATURES if name not in values]
    if missing:
        raise ValueError(f"missing features: {', '.join(missing)}")
    return {name: values[name] for name in FEATURES}
