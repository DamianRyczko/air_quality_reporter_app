"""The page, top to bottom: theme switch, weather tiles, pollutant chart, station cards, weather cards.

The look comes from ui/ (the pixel-neubrutal kit). Colours live in ui/tokens.py.
"""

import altair as alt
import pandas as pd
import streamlit as st

import config
from config import CAMS_COLUMNS, GIOS_INDEX_PREFIX, INDEX_LEVELS, MEASURED_STATION, POLLUTANTS, STATION_NAMES, s3_con
from s3_connector import get_app_data, get_prediction_data
from ui import charts
from ui import components as ui
from ui.theme import setup_page
from ui.tokens import THEME_LABELS, THEMES

# ---------------------------------------------------------------- theme (light / night)

if "theme" not in st.session_state:
    requested = st.query_params.get("theme", "light")
    st.session_state.theme = requested if requested in THEMES else "light"

setup_page("Jakość powietrza Wrocław", st.session_state.theme)


def remember_theme() -> None:
    st.query_params["theme"] = st.session_state.theme  # so the choice survives a page reload


with st.container(key="nbbar", horizontal=True):
    ui.html(ui.mono("WROCŁAW", bold=True))
    st.segmented_control(
        "Motyw", list(THEMES), format_func=THEME_LABELS.__getitem__, key="theme", required=True,
        label_visibility="collapsed", on_change=remember_theme,
    )  # fmt: skip


# ---------------------------------------------------------------- data


def for_display(df: pd.DataFrame) -> pd.DataFrame:
    """Sorted by hour, with measured_at moved from UTC to Polish time. Display only: the models need UTC."""
    polish = df["measured_at"].dt.tz_localize("UTC").dt.tz_convert("Europe/Warsaw").dt.tz_localize(None)
    return df.assign(measured_at=polish).sort_values("measured_at")


@st.cache_data(ttl="15m")  # read S3 at most every 15 minutes
def load_app_data() -> pd.DataFrame:
    return for_display(get_app_data(s3_con))


@st.cache_data(ttl="15m")
def load_prediction_data() -> pd.DataFrame:
    return for_display(get_prediction_data(s3_con))


def hour_label(ts: pd.Timestamp) -> str:
    return ts.strftime("%d.%m %H:%M")


def number(value: float, unit: str) -> str:
    return "—" if pd.isna(value) else f"{value:.1f} {unit}"


app_data = load_app_data()
prediction_data = load_prediction_data()

with st.container(key="nbpage"):
    ui.page_header("Jakość powietrza we Wrocławiu", eyebrow="GIOŚ · IMGW · Open-Meteo", subtitle="Aktualna pogoda i powietrze.")

    # ---------------------------------------------------------------- 1. weather tiles

    now = app_data.dropna(subset=["openmeteo_temperature"]).iloc[-1]  # newest hour that has weather
    ui.section_label("Pogoda teraz", meta=hour_label(now["measured_at"]))
    ui.stats(
        ui.stat("Temperatura", f"{now['openmeteo_temperature']:.1f}", unit="°C", active=True),
        ui.stat("Opad", f"{now['openmeteo_precipitation']:.1f}", unit="mm"),
        ui.stat("Wiatr", f"{now['openmeteo_wind_speed']:.1f}", unit="m/s", delta=f"PORYWY {now['openmeteo_wind_gusts']:.1f} m/s"),
        ui.stat("Wilgotność", f"{now['openmeteo_relative_humidity']:.0f}", unit="%"),
        ui.stat("Zachmurzenie", f"{now['openmeteo_cloud_cover']:.0f}", unit="%"),
    )

    # ---------------------------------------------------------------- 2. charts
    # Two charts with the same time window and the same y scale:
    #   Pomiary: GIOŚ measurements (solid) + forecast (dashed). The forecast is CAMS for now; the models' go here later.
    #   CAMS:    the CAMS model on its own, past hours solid and future hours dashed.

    def pollutant_chart(key: str, solid: pd.DataFrame, dashed: pd.DataFrame, names: tuple[str, str], status: str) -> None:
        # one row per (hour, pollutant, kind), which is the shape a multi-line chart needs
        long = pd.concat(
            [
                solid.melt("measured_at", chosen, "pollutant", "value").assign(kind=names[0]),
                dashed.melt("measured_at", chosen, "pollutant", "value").assign(kind=names[1]),
            ]
        ).dropna()
        chart = charts.lines(long, "measured_at:T", "value:Q").encode(
            x=alt.X("measured_at:T", title=None, axis=alt.Axis(format=time_format)),  # 24-hour clock
            y=alt.Y("value:Q", title="µg/m³", scale=alt.Scale(domain=[0, top])),  # same scale on both charts
            color=alt.Color("pollutant:N", title=None, scale=alt.Scale(domain=POLLUTANTS)),  # fixed colour per pollutant
            strokeDash=alt.StrokeDash("kind:N", title=None, scale=alt.Scale(domain=list(names), range=[[1, 0], [6, 4]])),
        )
        with ui.panel(key):
            charts.show(chart, key=key)
            ui.status_bar(status, end="CZAS POLSKI", inside=True)

    ui.section_label("Zanieczyszczenia", meta="µg/m³")
    windows = {"Następne 6 h": (24, 6, "%H:%M"), "Następne 24 h": (72, 24, "%d.%m %H:%M")}  # label -> (past h, forecast h, axis)
    window = st.segmented_control("Horyzont", list(windows), default="Następne 6 h", required=True)
    chosen = st.multiselect("Zanieczyszczenia", POLLUTANTS, default=POLLUTANTS)
    if chosen:
        past_hours, future_hours, time_format = windows[window]
        last = prediction_data.dropna(subset=POLLUTANTS, how="all")["measured_at"].iloc[-1]  # last measured hour
        start, end = last - pd.Timedelta(hours=past_hours), last + pd.Timedelta(hours=future_hours)

        cams = app_data.rename(columns={column: name for name, column in CAMS_COLUMNS.items()})
        measured = prediction_data[prediction_data["measured_at"].between(start, last)]
        cams_past = cams[cams["measured_at"].between(start, last)]
        cams_future = cams[cams["measured_at"].between(last, end)]  # starts at `last`, so the dashed line joins the solid one
        # the forecast on the Pomiary chart starts from the last measured point, so the two lines join there too
        forecast = pd.concat([measured.tail(1), cams_future[cams_future["measured_at"] > last]])
        top = float(pd.concat([measured[chosen], cams_past[chosen], cams_future[chosen]]).max().max()) * 1.05

        ui.label("Pomiary")
        pollutant_chart("pomiary", measured, forecast, ("Pomiar", "Prognoza"), f"OSTATNI POMIAR {hour_label(last)}")
        ui.label("CAMS")
        pollutant_chart("cams", cams_past, cams_future, ("CAMS", "Prognoza CAMS"), "MODEL CAMS · OPEN-METEO")
    else:
        ui.note("Wybierz co najmniej jedno zanieczyszczenie.")

    # ---------------------------------------------------------------- 3. station cards

    def level_tag(level: int) -> ui.Html:
        label, kind = INDEX_LEVELS.get(level, (f"Poziom {level}", "neutral"))
        return ui.tag(label, kind)

    # the index columns are gios_index_<station>_<pollutant>; group them by station
    stations: dict[str, dict[str, str]] = {}
    for column in app_data.columns:
        if column.startswith(GIOS_INDEX_PREFIX):
            station, pollutant = column.removeprefix(GIOS_INDEX_PREFIX).split("_", 1)
            stations.setdefault(station, {})[pollutant] = column

    station_cards = []
    for station, columns in sorted(stations.items()):
        published = app_data.dropna(subset=list(columns.values()), how="all")
        if published.empty:
            continue
        latest = published.iloc[-1]  # newest hour where this station has an index
        levels = {pollutant: int(latest[column]) for pollutant, column in columns.items() if pd.notna(latest[column])}
        lines: list[tuple[object, object]] = [(pollutant, level_tag(level)) for pollutant, level in levels.items()]
        if station == MEASURED_STATION:  # the only station with concentrations in the data
            measured = prediction_data[prediction_data["measured_at"] == latest["measured_at"]].iloc[0]
            lines = [(ui.two_line(pollutant, number(measured[str(pollutant)], "µg/m³")), tag) for pollutant, tag in lines]
        station_cards.append(
            ui.data_card(
                STATION_NAMES.get(station, station),
                {
                    "": [("Indeks ogólny", level_tag(max(levels.values())))],  # GIOŚ: the worst pollutant
                    f"Pomiar {hour_label(latest['measured_at'])}": lines,
                },
            )
        )

    ui.section_label("Stacje pomiarowe", meta="Indeks jakości powietrza GIOŚ")
    ui.card_row(*station_cards)

    # ---------------------------------------------------------------- 4. weather cards, one per quantity

    ui.section_label("Dane pogodowe", meta="IMGW · Open-Meteo")
    weather_cards = []
    for title, groups in config.WEATHER_CARDS.items():  # title -> {source: [(label, column, unit)]}
        # lines without data are left out, and so is a source or a card that ends up empty
        values = {}
        for src, rows in groups.items():
            lines = [(label, number(now[column], unit)) for label, column, unit in rows if pd.notna(now[column])]
            if lines:
                values[src] = lines
        if values:
            weather_cards.append(ui.data_card(title, values))
    ui.card_row(*weather_cards)
