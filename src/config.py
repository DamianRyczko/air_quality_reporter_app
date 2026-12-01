import os
from pathlib import Path

import duckdb

S3_REGION = "eu-north-1"
DATA_BUCKET = os.environ["DATA_BUCKET"]  # gold/ is read from here
MODELS_BUCKET = os.environ["MODELS_BUCKET"]  # model_best/ is downloaded from here

# the DuckDB S3 extensions are installed in the Docker image (Dockerfile), locally DuckDB downloads them on first use
s3_con = duckdb.connect()
# REFRESH auto: the ECS task role keys expire after a few hours, without it every S3 read fails with 403 until a restart
s3_con.sql(f"CREATE SECRET (TYPE s3, PROVIDER credential_chain, VALIDATION 'none', REFRESH auto, REGION '{S3_REGION}')")

PREDICTION_DATA = f"s3://{DATA_BUCKET}/gold/prediction_data.parquet"
APP_DATA = f"s3://{DATA_BUCKET}/gold/app_data.parquet"
UNITS_DATA = f"s3://{DATA_BUCKET}/gold/units.parquet"  # gold column -> unit

BEST_PREFIX = "model_best"  # the best model of each family and pollutant, kept up to date by the notebook
CACHE_DIR = Path("model_cache")  # warmup.py downloads model_best/ here

POLLUTANTS = ["NO2", "O3", "PM10", "PM2.5", "SO2"]

CAMS_COLUMNS = {"NO2": "cams_NO2", "O3": "cams_O3", "PM10": "cams_PM10", "PM2.5": "cams_PM2.5", "SO2": "cams_SO2"}
HORIZONS = [1, 2, 3, 4, 5, 6, 12, 24]

GIOS_INDEX_PREFIX = "gios_index_"  # gios_index_<station>_<pollutant>: GIOŚ index level
GIOS_VALUE_PREFIX = "gios_"  # gios_<station>_<pollutant>: concentration in µg/m³ (app_data, every station)
STATION_NAMES = {
    "AlWisn": "al. Wiśniowa",
    "Bartni": "ul. Bartnicza",
    "WybCon": "Wyb. J. Conrada-Korzeniowskiego",
}
INDEX_LEVELS = {
    0: ("Bardzo dobry", "info"),  # GIOŚ level -> (label, tag colour in ui.tag)
    1: ("Dobry", "info"),
    2: ("Umiarkowany", "highlight"),
    3: ("Dostateczny", "warn"),
    4: ("Zły", "bad"),
    5: ("Bardzo zły", "bad"),
}

# Weather cards: card title -> {source: [(label, app_data column)]}
WEATHER_CARDS = {
    "Temperatura": {
        "IMGW": [("powietrze", "imgw_air_temperature"), ("grunt", "imgw_ground_temperature")],
        "Open-Meteo": [("powietrze", "openmeteo_air_temperature")],
    },
    "Wilgotność": {
        "IMGW": [("względna", "imgw_relative_humidity")],
        "Open-Meteo": [("względna", "openmeteo_relative_humidity")],
    },
    "Opad": {
        "IMGW": [("10 minut", "imgw_precipitation_10min")],
        "Open-Meteo": [("godzina", "openmeteo_precipitation")],
    },
    "Wiatr": {
        "IMGW": [
            ("średni", "imgw_wind_speed"),
            ("maks.", "imgw_wind_max_speed"),
            ("kierunek", "imgw_wind_direction"),
        ],
        "Open-Meteo": [
            ("prędkość", "openmeteo_wind_speed"),
            ("porywy", "openmeteo_wind_gusts"),
            ("kierunek", "openmeteo_wind_direction"),
        ],
    },
    "Atmosfera": {
        "Open-Meteo": [
            ("ciśnienie", "openmeteo_atmospheric_pressure"),
            ("zachmurzenie", "openmeteo_cloud_cover"),
            ("warstwa graniczna", "openmeteo_boundary_layer_height"),
        ],
    },
}


LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"

ENSEMBLE_MODELS = ["xgboost", "lightgbm", "catboost"]  # "ensemble" on the chart is the mean of these
MODEL_NAMES = {"XGBoost": "xgboost", "LightGBM": "lightgbm", "CatBoost": "catboost", "Ridge": "ridge", "Ensemble": "ensemble"}

# Data alert above the charts. The models' input with gaps is GIOŚ data (the weather had none in a year of history).
NO_RECENT_DATA_HOURS = 3  # a pollutant with no measurement in this many last hours
DAY_GAP_HOURS = 3  # a longer gap in the last 24 h (the models forward-fill only up to 3 h)
WEEK_GAP_HOURS = 12  # a longer gap in the last 7 days

# Chart windows: label -> (hours of measurements shown, hours of forecast shown, time format on the axis)
CHART_WINDOWS = {
    "Następne 6 h": (24, 6, "%H:%M"),
    "Następne 24 h": (72, 24, "%d.%m %H:%M"),
}
