"""The Altair chart style for both themes.

Altair cannot read CSS variables, so the colours here are the plain hex values from tokens.py.
"""

from typing import Any

import altair as alt
import streamlit as st

from .tokens import CHART, MONO_STACK, THEMES


def get_palette() -> dict[str, Any]:
    """Hex colours of the active theme: BG, INK, MUTED, ... plus the chart colours (series, grid)."""
    theme = st.session_state.get("theme", "light")
    return {**THEMES[theme], **CHART[theme]}


def get_altair_config() -> dict[str, Any]:
    """Fonts, colours and axis style applied to every chart."""
    p = get_palette()
    mono = MONO_STACK
    return {
        "background": p["SURFACE"],
        "view": {"stroke": None},
        "font": mono,
        "axis": {
            "domainColor": p["LINE"],
            "domainWidth": 2,
            "tickColor": p["LINE"],
            "tickWidth": 2,
            "tickSize": 5,
            "labelColor": p["SOFT"],
            "labelFont": mono,
            "labelFontSize": 11,
            "titleColor": p["MUTED"],
            "titleFont": mono,
            "titleFontSize": 11,
            "titleFontWeight": 500,
            "grid": False,
        },
        "axisY": {"grid": True, "gridColor": p["grid"], "gridDash": [2, 4], "gridWidth": 1, "domain": False, "ticks": False},
        "legend": {
            "orient": "top",
            "direction": "horizontal",
            "labelColor": p["INK"],
            "labelFont": mono,
            "labelFontSize": 11,
            "symbolType": "square",
            "symbolStrokeColor": p["LINE"],
        },
        "range": {"category": list(p["series"])},  # line colours, always in this order
        "line": {"strokeWidth": 2.5},
    }


def lines(data: Any, height: int = 320) -> alt.Chart:
    """An empty line chart with tooltips; the caller adds .encode(...)."""
    return alt.Chart(data).mark_line(tooltip=True).properties(height=height)


def show(chart: Any, key: str) -> None:
    """Draw the chart in the active theme. theme=None stops Streamlit from restyling it."""
    st.altair_chart(chart.properties(config=get_altair_config()), width="stretch", theme=None, key=key)
