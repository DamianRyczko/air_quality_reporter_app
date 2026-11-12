import duckdb

s3_con = duckdb.connect(config={"home_directory": "/tmp"}) 
s3_con.sql("CREATE SECRET (TYPE s3, PROVIDER credential_chain, CHAIN 'env;config', VALIDATION 'none', REGION 'eu-north-1')")

S3_URL = "s3://weather-air-data-885427126159-eu-north-1-an/"
PREDICTION_DATA = f"{S3_URL}gold/prediction_data.parquet"
APP_DATA = f"{S3_URL}gold/app_data.parquet"

MODELS_BUCKET = ""  

POLLUTANTS = ["NO2", "O3", "PM10", "PM2.5", "SO2"]

CAMS_COLUMNS = {"NO2": "cams_NO2", "O3": "cams_O3", "PM10": "cams_pm_10", "PM2.5": "cams_pm_25", "SO2": "cams_SO2"}
HORIZONS = [1, 2, 3, 4, 5, 6, 12, 24] 

GIOS_INDEX_PREFIX = "gios_index_"  
MEASURED_STATION = "WybCon"  # the station whose concentrations are in prediction_data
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

# Weather cards: card title -> {source: [(label, app_data column, unit)]}
WEATHER_CARDS = {
    "Temperatura": {
        "IMGW": [("powietrze", "imgw_air_temperature", "°C"), ("grunt", "imgw_ground_temperature", "°C")],
        "Open-Meteo": [("powietrze", "openmeteo_temperature", "°C")],
    },
    "Wilgotność": {
        "IMGW": [("względna", "imgw_relative_humidity", "%")],
        "Open-Meteo": [("względna", "openmeteo_relative_humidity", "%")],
    },
    "Opad": {
        "IMGW": [("10 minut", "imgw_precipitation_10min", "mm")],
        "Open-Meteo": [("godzina", "openmeteo_precipitation", "mm")],
    },
    "Wiatr": {
        "IMGW": [
            ("średni", "imgw_wind_avg_speed", "m/s"),
            ("maks.", "imgw_wind_max_speed", "m/s"),
            ("kierunek", "imgw_wind_direction", "°"),
        ],
        "Open-Meteo": [
            ("prędkość", "openmeteo_wind_speed", "m/s"),
            ("porywy", "openmeteo_wind_gusts", "m/s"),
            ("kierunek", "openmeteo_wind_direction", "°"),
        ],
    },
    "Atmosfera": {
        "Open-Meteo": [
            ("ciśnienie", "openmeteo_atmospheric_pressure", "hPa"),
            ("zachmurzenie", "openmeteo_cloud_cover", "%"),
            ("warstwa graniczna", "openmeteo_boundary_layer_height", "m"),
        ],
    },
}
