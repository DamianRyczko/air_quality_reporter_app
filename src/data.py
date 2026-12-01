"""Turns the gold data and the model output into what the page shows. Plain pandas, no Streamlit, no S3."""

import logging

import pandas as pd

from config import (
    CAMS_COLUMNS,
    DAY_GAP_HOURS,
    ENSEMBLE_MODELS,
    GIOS_INDEX_PREFIX,
    GIOS_VALUE_PREFIX,
    NO_RECENT_DATA_HOURS,
    POLLUTANTS,
    WEEK_GAP_HOURS,
)

logger = logging.getLogger(__name__)


def to_polish_time(utc: pd.Series) -> pd.Series:
    """UTC -> Polish wall-clock time (CET in winter, CEST in summer), kept naive so charts show it as-is."""
    return utc.dt.tz_localize("UTC").dt.tz_convert("Europe/Warsaw").dt.tz_localize(None)


def prepare_for_display(data: pd.DataFrame) -> pd.DataFrame:
    """Sorted by hour, with measured_at in Polish time. Display only: the models need UTC."""
    return data.assign(measured_at=to_polish_time(data["measured_at"])).sort_values("measured_at")


def add_ensemble(forecasts: pd.DataFrame) -> pd.DataFrame:
    """Adds the "ensemble" model: the mean of ENSEMBLE_MODELS for each pollutant and hour."""
    members = forecasts[forecasts["model"].isin(ENSEMBLE_MODELS)]
    ensemble = members.groupby(["pollutant", "target_time"], as_index=False)["prediction"].mean()
    return pd.concat([forecasts, ensemble.assign(model="ensemble")], ignore_index=True)


def prepare_forecasts(forecasts: pd.DataFrame) -> pd.DataFrame:
    """Model output (UTC) -> one row per (model, pollutant, hour): measured_at in Polish time and the predicted value."""
    forecasts = add_ensemble(forecasts)
    return pd.DataFrame(
        {
            "model": forecasts["model"],
            "pollutant": forecasts["pollutant"],
            "measured_at": to_polish_time(forecasts["target_time"]),
            "value": forecasts["prediction"],
        }
    )


def get_last_measured_hour(prediction_data: pd.DataFrame) -> pd.Timestamp:
    """The newest hour with at least one pollutant measured. Future rows and a not yet published hour have none."""
    measured = prediction_data.dropna(subset=POLLUTANTS, how="all")
    return measured["measured_at"].iloc[-1]


def get_pollutant_values(data: pd.DataFrame, pollutants: list[str], start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Wide (one column per pollutant) -> long (measured_at, pollutant, value), hours start ... end, without empty values."""
    long = data.melt(id_vars="measured_at", value_vars=pollutants, var_name="pollutant", value_name="value")
    long = long.dropna(subset=["value"])
    return long[long["measured_at"].between(start, end)]


def get_cams_values(app_data: pd.DataFrame, pollutants: list[str], start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """The CAMS columns of app_data, as get_pollutant_values() returns them."""
    cams = app_data.rename(columns={column: pollutant for pollutant, column in CAMS_COLUMNS.items()})
    return get_pollutant_values(cams, pollutants, start, end)


def get_model_values(
    forecasts: pd.DataFrame, model: str, pollutants: list[str], start: pd.Timestamp, end: pd.Timestamp
) -> pd.DataFrame:
    """The rows of prepare_forecasts() output for one model, the chosen pollutants and hours start ... end."""
    is_chosen = forecasts["model"].eq(model) & forecasts["pollutant"].isin(pollutants)
    in_window = forecasts["measured_at"].between(start, end)
    return forecasts[is_chosen & in_window]


def get_hours_up_to(data: pd.DataFrame, now: pd.Timestamp, hours: int) -> pd.DataFrame:
    """The rows of the last `hours` hours, `now` included."""
    return data[data["measured_at"].between(now - pd.Timedelta(hours=hours - 1), now)]


def get_longest_gap(values: pd.Series) -> int:
    """The longest run of missing values. One row is one hour, so it is in hours."""
    missing = values.isna()
    runs = missing.groupby((~missing).cumsum()).sum()  # each group: one value followed by the gap after it
    return int(runs.max()) if not runs.empty else 0


def has_no_recent_data(prediction_data: pd.DataFrame, now: pd.Timestamp) -> bool:
    """True when some pollutant has no measurement in the last NO_RECENT_DATA_HOURS hours."""
    recent = get_hours_up_to(prediction_data, now, NO_RECENT_DATA_HOURS)
    return bool(recent[POLLUTANTS].isna().all().any())


def has_long_gap(prediction_data: pd.DataFrame, now: pd.Timestamp, hours: int, max_gap: int) -> bool:
    """True when some pollutant has a gap longer than max_gap hours in the last `hours` hours."""
    window = get_hours_up_to(prediction_data, now, hours)
    for pollutant in POLLUTANTS:
        if get_longest_gap(window[pollutant]) > max_gap:
            return True
    return False


def has_data_gaps(prediction_data: pd.DataFrame, now: pd.Timestamp) -> bool:
    """True when the models' input has gaps that can make the forecast worse (the limits are in config.py)."""
    return (
        has_no_recent_data(prediction_data, now)
        or has_long_gap(prediction_data, now, 24, DAY_GAP_HOURS)
        or has_long_gap(prediction_data, now, 7 * 24, WEEK_GAP_HOURS)
    )


def get_station_columns(columns: list[str]) -> dict[str, dict[str, str]]:
    """Groups the gios_index_<station>_<pollutant> columns: {station: {pollutant: column}}."""
    stations: dict[str, dict[str, str]] = {}
    for column in columns:
        if column.startswith(GIOS_INDEX_PREFIX):
            station, pollutant = column.removeprefix(GIOS_INDEX_PREFIX).split("_", 1)
            stations.setdefault(station, {})[pollutant] = column
    return stations


def get_station_levels(app_data: pd.DataFrame, columns: dict[str, str]) -> tuple[pd.Timestamp, dict[str, int]] | None:
    """The newest hour where the station has an index, and its level per pollutant. None if it has published nothing."""
    published = app_data.dropna(subset=list(columns.values()), how="all")
    if published.empty:
        return None
    latest = published.iloc[-1]
    levels = {}
    for pollutant, column in columns.items():
        if pd.notna(latest[column]):  # a pollutant the station did not publish that hour gets no level
            levels[pollutant] = int(latest[column])
    return latest["measured_at"], levels


def get_station_value(row: pd.Series, station: str, pollutant: str) -> float:
    """The concentration (µg/m³) the station measured in this app_data row; NaN if it has none."""
    return float(row.get(f"{GIOS_VALUE_PREFIX}{station}_{pollutant}", float("nan")))


def get_weather_lines(now: pd.Series, rows: list[tuple[str, str]], units: dict[str, str]) -> list[tuple[str, str]]:
    """rows: [(label, column)] -> [(label, "12.3 °C")]. A row without a value is left out."""
    lines = []
    for label, column in rows:
        if pd.notna(now[column]):
            lines.append((label, format_number(now[column], units[column])))
    return lines


def format_number(value: float, unit: str) -> str:
    return "—" if pd.isna(value) else f"{value:.1f} {unit}"


def format_hour(hour: pd.Timestamp) -> str:
    return hour.strftime("%d.%m %H:%M")
