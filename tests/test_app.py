"""The whole page, run without a browser on sample data. S3 and the models are replaced by fakes."""

import json
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import Element

from config import HORIZONS, POLLUTANTS
from tests.conftest import LAST_MEASURED

APP = str(Path(__file__).parent.parent / "src" / "app.py")
FAMILIES = ["xgboost", "lightgbm", "catboost", "ridge"]


class _FakeModel:
    def __init__(self, family: str, pollutant: str) -> None:
        self.family, self.pollutant = family, pollutant

    def predict(self, raw: pd.DataFrame) -> pd.DataFrame:
        rows = [
            {"pollutant": self.pollutant, "model": self.family, "issued_at": LAST_MEASURED, "horizon_h": horizon,
             "target_time": LAST_MEASURED + pd.Timedelta(hours=horizon), "prediction": 15.0}
            for horizon in HORIZONS
        ]  # fmt: skip
        return pd.DataFrame(rows)


def _fake_load_models() -> list[_FakeModel]:
    return [_FakeModel(family, pollutant) for family in FAMILIES for pollutant in POLLUTANTS]


def _broken_load_models() -> list[_FakeModel]:
    raise FileNotFoundError("no model_best/metadata.json")


def _raise_s3_error(s3_con: object) -> pd.DataFrame:
    raise OSError("S3 is not reachable")


def _page_text(page: AppTest) -> str:
    return "".join(element.proto.body for element in page.get("html"))


def _y_scale_domain(chart: Element) -> list[float]:
    spec = json.loads(chart.proto.spec)
    return spec["layer"][0]["encoding"]["y"]["scale"]["domain"]  # layer 0 is the lines, layer 1 the horizon rules


@pytest.fixture(autouse=True)
def sample_sources(
    monkeypatch: pytest.MonkeyPatch, app_data: pd.DataFrame, prediction_data: pd.DataFrame, units: dict[str, str]
) -> None:
    st.cache_data.clear()
    st.cache_resource.clear()
    monkeypatch.setattr("s3_connector.get_app_data", lambda s3_con: app_data)
    monkeypatch.setattr("s3_connector.get_prediction_data", lambda s3_con: prediction_data)
    monkeypatch.setattr("s3_connector.get_units", lambda s3_con: units)
    monkeypatch.setattr("models.load_models", _fake_load_models)


def test_page_shows_both_charts_and_the_cards():
    page = AppTest.from_file(APP).run()

    assert not page.exception
    assert len(page.get("vega_lite_chart")) == 2
    text = _page_text(page)
    assert "Wyb. J. Conrada-Korzeniowskiego" in text
    assert "ul. Bartnicza" not in text  # this station has published nothing, so it has no card
    assert "al. Wiśniowa" in text and "31.7 µg/m³" in text  # every station shows its concentrations, not only WybCon
    assert "18.0 µg/m³" in text
    assert "Temperatura" in text


def test_page_works_for_the_24_hour_window_and_every_model():
    page = AppTest.from_file(APP).run()

    page.button_group[1].set_value("Następne 24 h").run()
    for model in ["XGBoost", "LightGBM", "CatBoost", "Ridge", "Ensemble"]:
        page.button_group[2].set_value(model).run()
        assert not page.exception, model
        assert len(page.get("vega_lite_chart")) == 2, model


# WF-14. In the sample data CAMS forecasts more than the models, so a scale of its own per chart would differ.
def test_model_and_cams_charts_share_one_y_scale():
    page = AppTest.from_file(APP).run()

    model_chart, cams_chart = page.get("vega_lite_chart")
    assert _y_scale_domain(model_chart) == _y_scale_domain(cams_chart)


def test_page_says_so_when_s3_cannot_be_read(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("s3_connector.get_app_data", _raise_s3_error)

    page = AppTest.from_file(APP).run()

    assert not page.exception
    assert "Brak danych" in _page_text(page)


def test_page_shows_measurements_when_the_models_fail(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("models.load_models", _broken_load_models)

    page = AppTest.from_file(APP).run()

    assert not page.exception
    assert "Brak prognozy modelu" in _page_text(page)
    assert len(page.get("vega_lite_chart")) == 2
