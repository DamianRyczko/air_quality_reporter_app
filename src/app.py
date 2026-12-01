"""The page, top to bottom: theme switch, weather tiles, two pollutant charts, station cards, weather cards.

main() at the bottom is the page; every section above it is one show_*() function.
The numbers come from data.py, the look from ui/ (colours in ui/tokens.py, CSS in ui/style.css).
"""

import logging
from dataclasses import dataclass

import altair as alt
import pandas as pd
import streamlit as st

import models
from config import (
    CHART_WINDOWS,
    HORIZONS,
    INDEX_LEVELS,
    LOG_FORMAT,
    MODEL_NAMES,
    POLLUTANTS,
    STATION_NAMES,
    WEATHER_CARDS,
    s3_con,
)
from data import (
    format_hour,
    format_number,
    get_cams_values,
    get_last_measured_hour,
    get_model_values,
    get_pollutant_values,
    get_station_columns,
    get_station_levels,
    get_station_value,
    get_weather_lines,
    has_data_gaps,
    prepare_for_display,
    prepare_forecasts,
)
from s3_connector import get_app_data, get_prediction_data, get_units
from ui import charts
from ui import components as ui
from ui.theme import setup_page
from ui.tokens import THEME_LABELS, THEMES

logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)  # only the first run sets it up; later runs change nothing
logger = logging.getLogger("app")  # Streamlit runs this file as __main__, so the name is given by hand


# ---------------------------------------------------------------- loading (cached, so S3 is read at most every 15 minutes)


@st.cache_data(ttl="15m")
def load_app_data() -> pd.DataFrame:
    app_data = prepare_for_display(get_app_data(s3_con))
    logger.info("Loaded app data: %s rows, newest hour %s", len(app_data), app_data["measured_at"].max())
    return app_data


@st.cache_data(ttl="15m")
def load_prediction_data() -> pd.DataFrame:
    prediction_data = prepare_for_display(get_prediction_data(s3_con))
    logger.info(
        "Loaded prediction data: %s rows, last measured hour %s", len(prediction_data), get_last_measured_hour(prediction_data)
    )
    return prediction_data


@st.cache_data(ttl="15m")
def load_units() -> dict[str, str]:
    return get_units(s3_con)


@st.cache_data(ttl="15m")
def load_data_gaps() -> bool:
    now = pd.Timestamp.now("Europe/Warsaw").tz_localize(None).floor("h")  # measured_at on the page is Polish time
    gaps = has_data_gaps(load_prediction_data(), now)
    if gaps:
        logger.warning("GIOŚ data has gaps, the page shows the data alert")
    return gaps


@st.cache_resource(ttl="24h")  # the model files are reloaded once per day
def load_models() -> list[models.ForecastModel]:
    return models.load_models()


@st.cache_data(ttl="15m")
def load_forecasts() -> pd.DataFrame:
    raw = get_prediction_data(s3_con)  # the models get the raw UTC data
    forecasts = pd.concat([model.predict(raw) for model in load_models()], ignore_index=True)
    logger.info("Predicted %s values, issued at %s UTC", len(forecasts), forecasts["issued_at"].max())
    return prepare_forecasts(forecasts)


# ---------------------------------------------------------------- top bar


def remember_theme() -> None:
    st.query_params["theme"] = st.session_state.theme  # so the choice survives a page reload


def show_top_bar() -> None:
    with st.container(key="nbbar", horizontal=True):
        ui.html(ui.mono("WROCŁAW"))
        st.segmented_control(
            "Motyw",
            list(THEMES),
            format_func=THEME_LABELS.__getitem__,
            key="theme",
            required=True,
            label_visibility="collapsed",
            on_change=remember_theme,
        )


# ---------------------------------------------------------------- 1. weather tiles


def show_weather_tiles(now: pd.Series, units: dict[str, str]) -> None:
    ui.section_label("Pogoda teraz", meta=format_hour(now["measured_at"]))
    gusts = f"PORYWY {now['openmeteo_wind_gusts']:.1f} {units['openmeteo_wind_gusts']}"
    ui.stats(
        ui.stat("Temperatura", f"{now['openmeteo_air_temperature']:.1f}", unit=units["openmeteo_air_temperature"], active=True),
        ui.stat("Opad", f"{now['openmeteo_precipitation']:.1f}", unit=units["openmeteo_precipitation"]),
        ui.stat("Wiatr", f"{now['openmeteo_wind_speed']:.1f}", unit=units["openmeteo_wind_speed"], delta=gusts),
        ui.stat("Wilgotność", f"{now['openmeteo_relative_humidity']:.0f}", unit=units["openmeteo_relative_humidity"]),
        ui.stat("Zachmurzenie", f"{now['openmeteo_cloud_cover']:.0f}", unit=units["openmeteo_cloud_cover"]),
    )


# ---------------------------------------------------------------- 2. charts
# Two charts with the same hours and the same y scale. On both, the solid line is the GIOŚ measurements.
#   Model: dashed = what the chosen model predicts from those measurements.
#   CAMS:  dashed = the CAMS forecast for the same hours.


@dataclass
class ChartWindow:
    start: pd.Timestamp  # first hour on the chart
    last: pd.Timestamp  # last measured hour: the forecast starts here
    end: pd.Timestamp  # last hour on the chart
    time_format: str  # how hours are written on the x axis
    top: float  # top of the y axis


def build_pollutant_chart(
    measured: pd.DataFrame, forecast: pd.DataFrame, forecast_name: str, window: ChartWindow, unit: str
) -> alt.LayerChart:
    """measured and forecast are long frames: one row per (measured_at, pollutant) with a value."""
    if not forecast.empty:
        last_points = measured.groupby("pollutant").tail(1)
        forecast = pd.concat([last_points, forecast])  # the dashed line starts at the last measurement, so the two join
    long = pd.concat([measured.assign(kind="Pomiar"), forecast.assign(kind=forecast_name)])

    palette = charts.get_palette()
    dashes = alt.Scale(domain=["Pomiar", forecast_name], range=[[1, 0], [6, 4]])  # solid, dashed
    # the legend shows a short solid / dashed line instead of the default square
    # at the bottom: next to the pollutant legend at the top it doesn't fit on a phone
    dash_legend = alt.Legend(
        title=None, orient="bottom", symbolType="stroke", symbolSize=500, symbolStrokeWidth=2.5, symbolStrokeColor=palette["INK"]
    )
    # Mouse wheel zooms the time axis, dragging moves it, a double click goes back. Mouse only, so on a phone a swipe over
    # the chart still scrolls the page; there the chart toolbar has a full-screen button instead.
    zoom = alt.selection_interval(
        bind="scales", encodings=["x"], zoom="wheel!", translate="[mousedown, window:mouseup] > window:mousemove!"
    )
    time_range = [window.start.isoformat(), window.end.isoformat()]
    lines = (
        charts.lines(long)
        .encode(
            x=alt.X("measured_at:T", title=None, axis=alt.Axis(format=window.time_format), scale=alt.Scale(domain=time_range)),
            y=alt.Y("value:Q", title=unit, scale=alt.Scale(domain=[0, window.top])),
            color=alt.Color("pollutant:N", title=None, scale=alt.Scale(domain=POLLUTANTS)),  # a pollutant keeps its colour
            strokeDash=alt.StrokeDash("kind:N", scale=dashes, legend=dash_legend),
        )
        .add_params(zoom)
    )

    # thin vertical lines at the hours the models predict: +1 ... +6, +12, +24
    horizon_hours = [window.last + pd.Timedelta(hours=h) for h in HORIZONS]
    horizons = pd.DataFrame({"measured_at": [hour for hour in horizon_hours if hour <= window.end]})
    rules = alt.Chart(horizons).mark_rule(strokeDash=[2, 4], strokeWidth=1, color=palette["MUTED"]).encode(x="measured_at:T")
    return alt.LayerChart(layer=[lines, rules])


def show_data_alert() -> None:
    if load_data_gaps():
        ui.banner("Uwaga", "Wystąpiły błędy w pobieraniu danych z serwisów, prognozy mogą być mniej dokładne.")


def show_pollutant_chart(key: str, title: str, chart: alt.LayerChart, status: str) -> None:
    ui.label(title)
    with ui.panel(key):
        charts.show(chart, key=key)
        ui.status_bar(status, end="CZAS POLSKI")


def show_pollutant_charts(app_data: pd.DataFrame, prediction_data: pd.DataFrame, units: dict[str, str]) -> None:
    unit = units[POLLUTANTS[0]]  # all pollutants share one y axis, so they share one unit
    ui.section_label("Zanieczyszczenia", meta=unit)
    window_name = st.segmented_control("Horyzont", list(CHART_WINDOWS), default="Następne 6 h", required=True)
    model_name = st.segmented_control("Model", list(MODEL_NAMES), default="Ensemble", required=True)
    pollutants = st.multiselect("Zanieczyszczenia", POLLUTANTS, default=POLLUTANTS)
    if not pollutants:
        ui.note("Wybierz co najmniej jedno zanieczyszczenie.")
        return

    past_hours, future_hours, time_format = CHART_WINDOWS[window_name]
    last = get_last_measured_hour(prediction_data)
    start = last - pd.Timedelta(hours=past_hours)
    end = last + pd.Timedelta(hours=future_hours)

    try:
        forecasts = load_forecasts()
    except Exception:
        logger.error("Model forecasts failed, the chart shows measurements only", exc_info=True)
        forecasts = pd.DataFrame(columns=["model", "pollutant", "measured_at", "value"])
        ui.banner("Brak prognozy modelu", "Nie udało się policzyć prognozy. Wykres pokazuje same pomiary.")
    else:
        show_data_alert()

    measured = get_pollutant_values(prediction_data, pollutants, start, end)
    predicted = get_model_values(forecasts, MODEL_NAMES[model_name], pollutants, last, end)
    cams = get_cams_values(app_data, pollutants, last + pd.Timedelta(hours=1), end)

    top = float(pd.concat([measured, predicted, cams])["value"].max()) * 1.05  # one y scale for both charts
    window = ChartWindow(start, last, end, time_format, top)

    model_chart = build_pollutant_chart(measured, predicted, f"Prognoza {model_name}", window, unit)
    show_pollutant_chart("model", f"Model: {model_name}", model_chart, f"OSTATNI POMIAR {format_hour(last)}")
    cams_chart = build_pollutant_chart(measured, cams, "Prognoza CAMS", window, unit)
    show_pollutant_chart("cams", "CAMS", cams_chart, "MODEL CAMS · OPEN-METEO")


# ---------------------------------------------------------------- 3. station cards


def get_level_tag(level: int) -> ui.Html:
    label, kind = INDEX_LEVELS.get(level, (f"Poziom {level}", "neutral"))
    return ui.tag(label, kind)


def build_station_card(
    station: str, hour: pd.Timestamp, levels: dict[str, int], app_data: pd.DataFrame, units: dict[str, str]
) -> ui.Html:
    at_hour = app_data[app_data["measured_at"] == hour].iloc[0]
    lines: list[tuple[object, object]] = []
    for pollutant, level in levels.items():
        concentration = format_number(get_station_value(at_hour, station, pollutant), units[pollutant])
        lines.append((ui.two_line(pollutant, concentration), get_level_tag(level)))
    overall: list[tuple[object, object]] = [("Indeks ogólny", get_level_tag(max(levels.values())))]  # the worst pollutant decides
    return ui.data_card(STATION_NAMES.get(station, station), {"": overall, f"Pomiar {format_hour(hour)}": lines})


def show_station_cards(app_data: pd.DataFrame, units: dict[str, str]) -> None:
    ui.section_label("Stacje pomiarowe", meta="Indeks jakości powietrza GIOŚ")
    cards = []
    for station, columns in sorted(get_station_columns(list(app_data.columns)).items()):
        published = get_station_levels(app_data, columns)
        if published is None:
            logger.info("Station %s has no index in the data, its card is skipped", station)
            continue
        hour, levels = published
        cards.append(build_station_card(station, hour, levels, app_data, units))
    ui.card_row(*cards)


# ---------------------------------------------------------------- 4. weather cards, one per quantity


def show_weather_cards(now: pd.Series, units: dict[str, str]) -> None:
    ui.section_label("Dane pogodowe", meta="IMGW · Open-Meteo")
    cards = []
    for title, sources in WEATHER_CARDS.items():
        # a line without data is left out, and so is a source or a card that ends up empty
        groups: dict[str, list[tuple[str, str]]] = {}
        for source, rows in sources.items():
            lines = get_weather_lines(now, rows, units)
            if lines:
                groups[source] = lines
        if groups:
            cards.append(ui.data_card(title, groups))
    ui.card_row(*cards)


# ---------------------------------------------------------------- the page


def main() -> None:
    if "theme" not in st.session_state:
        requested = st.query_params.get("theme", "light")
        st.session_state.theme = requested if requested in THEMES else "light"
    setup_page("Jakość powietrza Wrocław", st.session_state.theme)
    show_top_bar()

    with st.container(key="nbpage"):
        ui.page_header(
            "Jakość powietrza we Wrocławiu", eyebrow="GIOŚ · IMGW · Open-Meteo", subtitle="Aktualna pogoda i powietrze."
        )
        try:
            app_data = load_app_data()
            prediction_data = load_prediction_data()
            units = load_units()
        except Exception:
            logger.critical("Reading the gold data from S3 failed", exc_info=True)
            ui.banner("Brak danych", "Nie udało się pobrać danych. Spróbuj ponownie za kilka minut.")
            return

        now = app_data.dropna(subset=["openmeteo_air_temperature"]).iloc[-1]  # newest hour that has weather
        show_weather_tiles(now, units)
        show_pollutant_charts(app_data, prediction_data, units)
        show_station_cards(app_data, units)
        show_weather_cards(now, units)


main()
