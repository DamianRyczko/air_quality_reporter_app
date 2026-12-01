import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from config import HORIZONS, POLLUTANTS
from models.loader import ForecastModel, download_best_models
from tests.conftest import LAST_MEASURED

RUN_ID = "2026-11-16T01-03-11Z"


def _model(monkeypatch: pytest.MonkeyPatch, predictions: list[float], approach: str = "delta", features=POLLUTANTS):
    """A ForecastModel for NO2 that reads no model files and always predicts `predictions`."""
    monkeypatch.setattr("models.loader.get_model", lambda family, paths: None)
    monkeypatch.setattr("models.loader.get_predictions", lambda model, X: np.array([predictions]))
    entry = {"family": "xgboost", "pollutant": "NO2", "approach": approach, "native_files": ["xgboost_no2.ubj"]}
    metadata = {"horizons_h": HORIZONS[: len(predictions)], "feature_columns": features}
    return ForecastModel(Path("unused"), entry, metadata)


class _FakeS3:
    """Stands in for the boto3 S3 client: serves model_best/metadata.json and "downloads" small files."""

    def __init__(self, run_id: str) -> None:
        self.run_id = run_id
        self.downloaded: list[str] = []

    def get_object(self, Bucket: str, Key: str) -> dict:
        entry = {"family": "xgboost", "pollutant": "NO2", "approach": "delta", "native_files": ["xgboost_no2.ubj"]}
        metadata = {"run_id": self.run_id, "models": {"xgboost_no2": entry}}
        return {"Body": io.BytesIO(json.dumps(metadata).encode())}

    def download_file(self, bucket: str, key: str, target: str) -> None:
        self.downloaded.append(key)
        Path(target).write_text("weights")


def test_delta_model_adds_the_current_concentration(monkeypatch: pytest.MonkeyPatch, prediction_data: pd.DataFrame):
    model = _model(monkeypatch, [1.0, -2.0])  # NO2 in the sample data is 10

    forecast = model.predict(prediction_data)

    assert forecast["prediction"].tolist() == [11.0, 8.0]


def test_prediction_is_never_below_zero(monkeypatch: pytest.MonkeyPatch, prediction_data: pd.DataFrame):
    model = _model(monkeypatch, [-50.0, 2.0], approach="level")

    forecast = model.predict(prediction_data)

    assert forecast["prediction"].tolist() == [0.0, 2.0]


def test_forecast_starts_at_the_last_measured_hour(monkeypatch: pytest.MonkeyPatch, prediction_data: pd.DataFrame):
    model = _model(monkeypatch, [7.0] * len(HORIZONS))

    forecast = model.predict(prediction_data)

    assert set(forecast["issued_at"]) == {LAST_MEASURED}
    assert forecast["horizon_h"].tolist() == HORIZONS
    assert forecast["target_time"].tolist() == [LAST_MEASURED + pd.Timedelta(hours=h) for h in HORIZONS]


def test_no_forecast_without_a_measurement(monkeypatch: pytest.MonkeyPatch, prediction_data: pd.DataFrame):
    model = _model(monkeypatch, [7.0])
    prediction_data["NO2"] = np.nan

    assert model.predict(prediction_data).empty


def test_feature_the_models_were_trained_on_must_exist(monkeypatch: pytest.MonkeyPatch, prediction_data: pd.DataFrame):
    model = _model(monkeypatch, [7.0], features=["NO2", "feature_removed_from_the_pipeline"])

    with pytest.raises(ValueError, match="feature_removed_from_the_pipeline"):
        model.predict(prediction_data)


def test_files_already_in_the_cache_are_not_downloaded_again(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    s3 = _FakeS3(RUN_ID)
    monkeypatch.setattr("models.loader.boto3.client", lambda *args, **kwargs: s3)
    monkeypatch.setattr("models.loader.CACHE_DIR", tmp_path)

    folder = download_best_models()
    download_best_models()

    assert folder == tmp_path / "model_best" / RUN_ID
    assert s3.downloaded.count("model_best/xgboost_no2.ubj") == 1


def test_a_new_training_run_is_downloaded_again(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    s3 = _FakeS3(RUN_ID)
    monkeypatch.setattr("models.loader.boto3.client", lambda *args, **kwargs: s3)
    monkeypatch.setattr("models.loader.CACHE_DIR", tmp_path)

    download_best_models()
    s3.run_id = "2026-12-01T10-00-00Z"  
    download_best_models()

    assert s3.downloaded.count("model_best/xgboost_no2.ubj") == 2
