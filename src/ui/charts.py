"""Chart themes for both palettes: Altair (comes with Streamlit), Plotly and matplotlib.

Chart libraries parse colors themselves and cannot read CSS variables, so everything here uses the
plain hex values from tokens.CHART. No chart library or Streamlit is imported at the top of this
file, so a notebook or script can use it with only tokens.py beside it.

Square marks, not rounded: the corners of a chart follow the corners of the page.
"""

import sys
from typing import Any

from .tokens import CHART, F, THEMES


def active(theme: str | None = None) -> str:
    """The theme to draw in: the one given, else the running app's, else light."""
    if theme:
        return theme
    st = sys.modules.get("streamlit")
    if st is not None and st.runtime.exists():
        return st.session_state.get("theme", "light")
    return "light"


def palette(theme: str | None = None) -> dict[str, Any]:
    """Hex values for one theme: BG, INK, ... from the tokens plus series, sequential, diverging, grid, band."""
    name = active(theme)
    return {**THEMES[name], **CHART[name]}


# ---------------------------------------------------------------- Altair


def altair_config(theme: str | None = None) -> dict[str, Any]:
    p = palette(theme)
    axis = dict(
        domainColor=p["LINE"],
        domainWidth=2,
        tickColor=p["LINE"],
        tickWidth=2,
        tickSize=5,
        labelColor=p["SOFT"],
        labelFont=F.MONO_STACK,
        labelFontSize=11,
        titleColor=p["MUTED"],
        titleFont=F.MONO_STACK,
        titleFontSize=11,
        titleFontWeight=500,
        grid=False,
    )
    return dict(
        background=p["SURFACE"],
        view=dict(stroke=None),
        font=F.MONO_STACK,
        axis=axis,
        axisY=dict(grid=True, gridColor=p["grid"], gridDash=[2, 4], gridWidth=1, domain=False, ticks=False),
        legend=dict(
            orient="top",
            direction="horizontal",
            labelColor=p["INK"],
            labelFont=F.MONO_STACK,
            labelFontSize=11,
            titleColor=p["MUTED"],
            titleFont=F.MONO_STACK,
            titleFontSize=11,
            symbolType="square",
            symbolStrokeColor=p["LINE"],
        ),
        title=dict(color=p["INK"], font=F.MONO_STACK, fontSize=13, fontWeight=700, anchor="start"),
        range=dict(category=list(p["series"]), ordinal=list(p["sequential"]), heatmap=list(p["sequential"]), ramp=list(p["sequential"])),
        bar=dict(stroke=p["LINE"], strokeWidth=2, fill=p["ACCENT"]),
        rect=dict(stroke=p["SURFACE"], strokeWidth=2),
        line=dict(strokeWidth=2.5, color=p["INK"]),
        point=dict(filled=True, shape="square", size=64),
        square=dict(size=64),
        rule=dict(color=p["LINE"]),
    )


def _rows(data: Any) -> Any:
    """Altair takes a DataFrame as it is, but a plain list of dicts must be wrapped."""
    import altair as alt

    return alt.Data(values=data) if isinstance(data, list) else data


def bars(data: Any, x: str, y: str, theme: str | None = None, highlight: Any = None, horizontal: bool = False, height: int = 320) -> Any:
    """Flat outlined bars. x and y are Altair shorthand. highlight: the x value that gets the accent fill, the others stay plain."""
    import altair as alt

    p = palette(theme)
    fill: Any = alt.value(p["ACCENT"])
    if highlight is not None:
        field = x.split(":")[0]
        fill = alt.condition(alt.datum[field] == highlight, alt.value(p["ACCENT"]), alt.value(p["SURFACE_RAISED"]))
    if horizontal:
        encoding = dict(x=alt.X(y), y=alt.Y(x, sort=None))
    else:
        encoding = dict(x=alt.X(x, sort=None), y=alt.Y(y))
    return alt.Chart(_rows(data)).mark_bar(tooltip=True).encode(color=fill, **encoding).properties(height=height)


def lines(data: Any, x: str, y: str, color: str | None = None, theme: str | None = None, step: bool = False, height: int = 320) -> Any:
    """Lines in the fixed series order. step=True draws square steps, which suit the pixel look."""
    import altair as alt

    mark = alt.Chart(_rows(data)).mark_line(interpolate="step-after" if step else "linear", tooltip=True)
    encoding = dict(x=alt.X(x), y=alt.Y(y))
    if color:
        encoding["color"] = alt.Color(color)
    else:
        encoding["color"] = alt.value(palette(theme)["INK"])  # one series is ink, it needs no legend
    return mark.encode(**encoding).properties(height=height)


def heat(data: Any, x: str, y: str, value: str, theme: str | None = None, steps: int = 5, height: int = 320) -> Any:
    """A blocky heatmap: a few flat steps of one hue, split by a gap, instead of a smooth gradient."""
    import altair as alt

    colors = list(palette(theme)["sequential"])
    picked = [colors[round(i * (len(colors) - 1) / (steps - 1))] for i in range(steps)]
    scale = alt.Scale(type="quantize", range=picked)
    chart = alt.Chart(_rows(data)).mark_rect(tooltip=True)
    return chart.encode(x=alt.X(x), y=alt.Y(y), color=alt.Color(value, scale=scale)).properties(height=height)


def threshold(chart: Any, value: float, label: str, theme: str | None = None) -> Any:
    """A dashed horizontal limit with its name on it."""
    import altair as alt

    p = palette(theme)
    line = alt.Chart({"values": [{"y": value, "t": label}]}).encode(y=alt.Y("y:Q"))
    rule = line.mark_rule(color=p["ALERT"], strokeDash=[6, 4], strokeWidth=2)
    text = line.mark_text(align="left", dy=-8, dx=4, font=F.MONO_STACK, fontSize=11, fontWeight=700, color=p["INK"]).encode(
        text="t:N", x=alt.value(0)
    )
    return chart + rule + text


# ---------------------------------------------------------------- Plotly


def plotly_layout(theme: str | None = None) -> dict[str, Any]:
    p = palette(theme)
    tick = dict(family=F.MONO_STACK, color=p["SOFT"], size=11)
    title = dict(font=dict(family=F.MONO_STACK, size=11, color=p["MUTED"]))
    return dict(
        font=dict(family=F.MONO_STACK, color=p["INK"], size=12),
        paper_bgcolor=p["SURFACE"],
        plot_bgcolor=p["SURFACE"],
        colorway=list(p["series"]),
        hoverlabel=dict(bgcolor=p["INK"], bordercolor=p["INK"], font=dict(color=p["BG"], family=F.MONO_STACK)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(family=F.MONO_STACK, size=11, color=p["INK"])),
        margin=dict(l=56, r=20, t=48, b=44),
        hovermode="x unified",
        xaxis=dict(showgrid=False, linecolor=p["LINE"], linewidth=2, ticks="outside", tickcolor=p["LINE"], zeroline=False, tickfont=tick, title=title),
        yaxis=dict(showgrid=True, gridcolor=p["grid"], griddash="dot", linecolor=p["LINE"], linewidth=2, zeroline=False, tickfont=tick, title=title),
    )


def style_plotly(fig: Any, theme: str | None = None) -> Any:
    """Write the style straight into the figure, keeping anything already set.

    Streamlit fills empty layout keys from the app theme, and that beats values from a Plotly template.
    """
    layout = plotly_layout(theme)
    x_axis, y_axis = layout.pop("xaxis"), layout.pop("yaxis")
    _fill(fig.layout, layout)
    fig.for_each_xaxis(lambda axis: _fill(axis, x_axis))
    fig.for_each_yaxis(lambda axis: _fill(axis, y_axis))
    fig.update_traces(marker_line=dict(color=palette(theme)["LINE"], width=2), selector=dict(type="bar"))
    return fig


def _fill(obj: Any, values: dict[str, Any]) -> None:
    """Set values only where the figure has nothing explicit, recursing into nested objects."""
    for key, value in values.items():
        current = obj[key]
        if isinstance(value, dict):
            _fill(current, value)
        elif current is None:
            obj[key] = value


# ---------------------------------------------------------------- matplotlib


def mpl_rc(theme: str | None = None) -> dict[str, Any]:
    """rcParams for one theme: `with plt.style.context(mpl_rc("dark")):`, or plt.rcParams.update(...)."""
    p = palette(theme)
    colors = ", ".join(repr(c) for c in p["series"])
    return {
        "figure.facecolor": p["BG"],
        "savefig.facecolor": p["BG"],
        "axes.facecolor": p["SURFACE"],
        "axes.edgecolor": p["LINE"],
        "axes.linewidth": 2,
        "axes.labelcolor": p["MUTED"],
        "axes.titlecolor": p["INK"],
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "axes.axisbelow": True,
        "axes.prop_cycle": f"cycler('color', [{colors}])",
        "grid.color": p["MUTED"],
        "grid.alpha": 0.3,
        "grid.linestyle": ":",
        "text.color": p["INK"],
        "xtick.color": p["SOFT"],
        "ytick.color": p["SOFT"],
        "xtick.major.width": 2,
        "ytick.major.width": 2,
        "font.family": "monospace",
        "font.monospace": [F.MONO, "DejaVu Sans Mono"],
        "lines.linewidth": 2.5,
        "patch.edgecolor": p["LINE"],
        "patch.force_edgecolor": True,
        "patch.linewidth": 2,
        "legend.frameon": True,
        "legend.fancybox": False,
        "legend.framealpha": 1,
        "legend.facecolor": p["SURFACE"],
        "legend.edgecolor": p["LINE"],
    }


# ---------------------------------------------------------------- Streamlit


def show(chart: Any, key: str | None = None, theme: str | None = None) -> None:
    """Render an Altair or Plotly chart in the active theme. theme=None on the Streamlit call stops it restyling the chart."""
    import streamlit as st

    if hasattr(chart, "to_plotly_json"):
        st.plotly_chart(style_plotly(chart, theme), width="stretch", theme=None, key=key, config={"displaylogo": False})
    else:
        st.altair_chart(chart.properties(config=altair_config(theme)), width="stretch", theme=None, key=key)
