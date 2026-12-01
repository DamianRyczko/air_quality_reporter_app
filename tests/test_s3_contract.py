"""Reads the real gold files. Fails when the transformer changed something this app depends on.

Not part of the normal run: mise run test-contract (needs AWS access).
"""

import pandas as pd
import pytest

from config import CAMS_COLUMNS, DATA_BUCKET, GIOS_INDEX_PREFIX, GIOS_VALUE_PREFIX, POLLUTANTS, WEATHER_CARDS, s3_con
from data import get_last_measured_hour, get_station_columns
from models.features import RAW_COLUMNS
from s3_connector import get_app_data, get_prediction_data, get_units

pytestmark = pytest.mark.contract


def get_card_columns() -> set[str]:
    columns = set()
    for sources in WEATHER_CARDS.values():
        for rows in sources.values():
            for _label, column in rows:
                columns.add(column)
    return columns


def test_app_data_has_every_column_the_page_reads():
    app_data = get_app_data(s3_con)

    needed = get_card_columns() | set(CAMS_COLUMNS.values())
    assert not needed - set(app_data.columns)
    assert any(column.startswith(GIOS_INDEX_PREFIX) for column in app_data.columns)


# The page takes every unit from gold/units.parquet; a column without one would stop the page with a KeyError.
def test_units_cover_every_column_the_page_shows():
    units = get_units(s3_con)

    assert not (get_card_columns() | set(POLLUTANTS)) - set(units)


def test_every_station_with_an_index_has_its_concentrations():
    app_data = get_app_data(s3_con)

    stations = get_station_columns(list(app_data.columns))
    for station in stations:
        assert any(column.startswith(f"{GIOS_VALUE_PREFIX}{station}_") for column in app_data.columns), station


def test_prediction_data_has_every_column_the_models_need():
    prediction_data = get_prediction_data(s3_con)

    assert not set(RAW_COLUMNS) - set(prediction_data.columns)


def test_prediction_data_is_hourly_with_240_hours_of_history_and_24_future_hours():
    prediction_data = get_prediction_data(s3_con).sort_values("measured_at")

    steps = prediction_data["measured_at"].diff().dropna()
    assert (steps == pd.Timedelta(hours=1)).all()  # the models' lag features count rows as hours
    now = pd.Timestamp.now("UTC").tz_localize(None).floor("h")
    last_measured = get_last_measured_hour(prediction_data)
    assert prediction_data["measured_at"].max() == now + pd.Timedelta(hours=24)
    # dry_hours counts up to 240 h back from the last measurement; with less history it says 240 for a shorter dry spell
    assert prediction_data["measured_at"].min() <= last_measured - pd.Timedelta(hours=240)
    assert last_measured >= now - pd.Timedelta(hours=6)  # GIOŚ data is not stale


def test_train_dataset_is_at_most_a_day_old():
    train_dataset = f"s3://{DATA_BUCKET}/gold/train_dataset.parquet"
    newest = s3_con.sql(f"SELECT max(measured_at) FROM read_parquet('{train_dataset}')").fetchall()[0][0]

    now = pd.Timestamp.now("UTC").tz_localize(None).floor("h")
    assert newest >= now - pd.Timedelta(hours=25)
