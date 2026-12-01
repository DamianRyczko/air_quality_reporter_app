"""Sample gold data, shaped like the real files: one row per hour, measured_at in UTC, future rows at the end."""

import os

import numpy as np
import pandas as pd
import pytest

os.environ.setdefault("DATA_BUCKET", "test-data-bucket")  # config reads both at import; only the contract tests reach S3
os.environ.setdefault("MODELS_BUCKET", "test-models-bucket")

from config import POLLUTANTS  # noqa: E402

LAST_MEASURED = pd.Timestamp("2026-01-15 12:00")  # UTC; the hour after it is "now", not yet published by GIOŚ
HOURS = pd.date_range(end=LAST_MEASURED + pd.Timedelta(hours=25), periods=192, freq="h")
MEASURED = HOURS <= LAST_MEASURED
PAST = HOURS <= LAST_MEASURED + pd.Timedelta(hours=1)


@pytest.fixture
def prediction_data() -> pd.DataFrame:
    data = pd.DataFrame({"measured_at": HOURS})
    for i, pollutant in enumerate(POLLUTANTS):
        data[pollutant] = np.where(MEASURED, 10.0 + i, np.nan)
    weather = ["temperature", "relative_humidity", "atmospheric_pressure", "precipitation", "wind_speed", "wind_direction"]
    for column in weather + ["wind_gusts", "soil_temperature", "cloud_cover", "boundary_layer_height"]:
        data[column] = 5.0  # future rows hold the forecast, so no gaps
    return data


@pytest.fixture
def units() -> dict[str, str]:
    """A unit for every column the page shows, like gold/units.parquet."""
    weather = {"air_temperature": "°C", "ground_temperature": "°C", "relative_humidity": "%", "precipitation": "mm",
               "precipitation_10min": "mm", "wind_speed": "m/s", "wind_max_speed": "m/s", "wind_max_speed_10min": "m/s",
               "wind_gusts": "m/s", "wind_direction": "°", "atmospheric_pressure": "hPa", "cloud_cover": "%",
               "boundary_layer_height": "m"}  # fmt: skip
    units = {pollutant: "µg/m³" for pollutant in POLLUTANTS}
    for parameter, unit in weather.items():
        units[f"imgw_{parameter}"] = unit
        units[f"openmeteo_{parameter}"] = unit
    return units


@pytest.fixture
def app_data() -> pd.DataFrame:
    data = pd.DataFrame({"measured_at": HOURS})
    openmeteo = ["air_temperature", "relative_humidity", "atmospheric_pressure", "precipitation", "wind_speed", "wind_direction"]
    for column in openmeteo + ["wind_gusts", "cloud_cover", "boundary_layer_height"]:
        data[f"openmeteo_{column}"] = np.where(PAST, 3.0, np.nan)
    imgw = ["ground_temperature", "air_temperature", "relative_humidity", "precipitation_10min", "wind_direction"]
    for column in imgw + ["wind_speed", "wind_max_speed", "wind_max_speed_10min"]:
        data[f"imgw_{column}"] = np.where(PAST, 2.0, np.nan)
    for column in ["cams_PM10", "cams_PM2.5", "cams_NO2", "cams_O3", "cams_SO2"]:
        data[column] = 20.0  # CAMS is a forecast, so the future rows have it too
    data["gios_index_WybCon_PM10"] = np.where(MEASURED, 1.0, np.nan)
    data["gios_index_WybCon_PM2.5"] = np.where(MEASURED, 3.0, np.nan)
    data["gios_index_AlWisn_NO2"] = np.where(MEASURED, 0.0, np.nan)
    data["gios_index_Bartni_NO2"] = np.nan  # a station that has published nothing
    data["gios_WybCon_PM10"] = np.where(MEASURED, 18.0, np.nan)  # concentrations, µg/m³
    data["gios_WybCon_PM2.5"] = np.where(MEASURED, 11.1, np.nan)
    data["gios_AlWisn_NO2"] = np.where(MEASURED, 31.7, np.nan)
    return data
