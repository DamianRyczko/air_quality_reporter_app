import numpy as np
import pandas as pd

from data import (
    add_ensemble,
    get_cams_values,
    get_last_measured_hour,
    get_pollutant_values,
    get_station_columns,
    get_station_levels,
    get_station_value,
    get_weather_lines,
    has_data_gaps,
    prepare_forecasts,
    to_polish_time,
)
from tests.conftest import LAST_MEASURED


def _forecast(model: str, prediction: float, pollutant: str = "NO2") -> dict:
    return {"pollutant": pollutant, "model": model, "target_time": pd.Timestamp("2026-01-15 13:00"), "prediction": prediction}


def test_winter_time_is_one_hour_ahead_of_utc():
    utc = pd.Series([pd.Timestamp("2026-01-15 12:00")])

    assert to_polish_time(utc)[0] == pd.Timestamp("2026-01-15 13:00")


def test_summer_time_is_two_hours_ahead_of_utc():
    utc = pd.Series([pd.Timestamp("2026-07-15 12:00")])

    assert to_polish_time(utc)[0] == pd.Timestamp("2026-07-15 14:00")


def test_ensemble_is_mean_of_three_boosting_models_without_ridge():
    forecasts = pd.DataFrame(
        [
            _forecast("xgboost", 10.0),
            _forecast("lightgbm", 20.0),
            _forecast("catboost", 30.0),
            _forecast("ridge", 1000.0),
        ]
    )

    with_ensemble = add_ensemble(forecasts)

    ensemble = with_ensemble[with_ensemble["model"] == "ensemble"]
    assert ensemble["prediction"].tolist() == [20.0]
    assert len(with_ensemble) == 5


def test_forecast_hours_are_shown_in_polish_time():
    forecasts = prepare_forecasts(pd.DataFrame([_forecast("xgboost", 10.0)]))

    assert set(forecasts["measured_at"]) == {pd.Timestamp("2026-01-15 14:00")}
    assert list(forecasts.columns) == ["model", "pollutant", "measured_at", "value"]


def test_last_measured_hour_skips_future_and_unpublished_hours(prediction_data: pd.DataFrame):
    assert get_last_measured_hour(prediction_data) == LAST_MEASURED


def test_last_measured_hour_needs_only_one_pollutant(prediction_data: pd.DataFrame):
    next_hour = LAST_MEASURED + pd.Timedelta(hours=1)
    prediction_data.loc[prediction_data["measured_at"] == next_hour, "O3"] = 40.0

    assert get_last_measured_hour(prediction_data) == next_hour


def test_pollutant_values_cover_only_the_window_and_chosen_pollutants(prediction_data: pd.DataFrame):
    start = LAST_MEASURED - pd.Timedelta(hours=24)
    end = LAST_MEASURED + pd.Timedelta(hours=6)

    values = get_pollutant_values(prediction_data, ["NO2", "PM2.5"], start, end)

    assert set(values["pollutant"]) == {"NO2", "PM2.5"}
    assert values["measured_at"].min() == start
    assert values["measured_at"].max() == LAST_MEASURED  # the future rows have no measurements, so they are gone
    assert len(values) == 2 * 25


def test_cams_values_are_named_like_the_pollutants(app_data: pd.DataFrame):
    start = LAST_MEASURED + pd.Timedelta(hours=1)
    end = LAST_MEASURED + pd.Timedelta(hours=6)

    values = get_cams_values(app_data, ["PM2.5", "PM10"], start, end)

    assert set(values["pollutant"]) == {"PM2.5", "PM10"}
    assert len(values) == 2 * 6


def test_index_columns_are_grouped_by_station():
    index_columns = ["gios_index_WybCon_PM10", "gios_index_WybCon_PM2.5", "gios_index_Bartni_NO2"]
    columns = ["measured_at", "cams_NO2", *index_columns, "gios_WybCon_PM10"]  # a concentration column is not an index

    assert get_station_columns(columns) == {
        "WybCon": {"PM10": "gios_index_WybCon_PM10", "PM2.5": "gios_index_WybCon_PM2.5"},
        "Bartni": {"NO2": "gios_index_Bartni_NO2"},
    }


def test_station_levels_come_from_the_newest_published_hour(app_data: pd.DataFrame):
    columns = get_station_columns(list(app_data.columns))["WybCon"]
    app_data.loc[app_data["measured_at"] == LAST_MEASURED, "gios_index_WybCon_PM10"] = np.nan  # PM10 not published yet

    hour, levels = get_station_levels(app_data, columns)

    assert hour == LAST_MEASURED
    assert levels == {"PM2.5": 3}


def test_station_that_published_nothing_has_no_levels(app_data: pd.DataFrame):
    columns = get_station_columns(list(app_data.columns))["Bartni"]

    assert get_station_levels(app_data, columns) is None


def test_station_value_is_the_concentration_of_that_station(app_data: pd.DataFrame):
    row = app_data[app_data["measured_at"] == LAST_MEASURED].iloc[0]

    assert get_station_value(row, "AlWisn", "NO2") == 31.7
    assert np.isnan(get_station_value(row, "AlWisn", "PM10"))  # the station does not measure it


def test_weather_line_without_data_is_left_out():
    now = pd.Series({"imgw_air_temperature": 4.26, "imgw_ground_temperature": np.nan})
    rows = [("powietrze", "imgw_air_temperature"), ("grunt", "imgw_ground_temperature")]
    units = {"imgw_air_temperature": "°C", "imgw_ground_temperature": "°C"}

    assert get_weather_lines(now, rows, units) == [("powietrze", "4.3 °C")]


# The hour after LAST_MEASURED is "now" and, as usual, not published yet: on its own that is no alert.
def test_pollutant_without_a_measurement_in_the_last_3_hours_counts_as_a_gap(prediction_data: pd.DataFrame):
    now = LAST_MEASURED + pd.Timedelta(hours=1)
    assert not has_data_gaps(prediction_data, now)

    prediction_data.loc[prediction_data["measured_at"] >= now - pd.Timedelta(hours=2), "SO2"] = np.nan

    assert has_data_gaps(prediction_data, now)


def test_gap_over_3_hours_in_the_last_day_counts_as_a_gap(prediction_data: pd.DataFrame):
    now = LAST_MEASURED + pd.Timedelta(hours=1)
    three_hours = prediction_data["measured_at"].between(now - pd.Timedelta(hours=10), now - pd.Timedelta(hours=8))
    prediction_data.loc[three_hours, "PM10"] = np.nan
    assert not has_data_gaps(prediction_data, now)  # the models forward-fill a gap of up to 3 h

    prediction_data.loc[prediction_data["measured_at"] == now - pd.Timedelta(hours=7), "PM10"] = np.nan

    assert has_data_gaps(prediction_data, now)
