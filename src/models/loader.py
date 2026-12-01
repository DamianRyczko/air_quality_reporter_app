"""Loads the best air quality forecast models (s3://<bucket>/model_best/, kept up to date by the training notebook).

    models = load_models()                  # list of ForecastModel, one per model family and pollutant
    for model in models:
        forecast = model.predict(raw)       # raw = prediction_data.parquet as a DataFrame

How each family is read must match how the notebook saves it (the `save` method of its family class).
"""

import json
import logging
from pathlib import Path

import boto3
import lightgbm as lgb
import numpy as np
import onnxruntime as ort
import pandas as pd
import xgboost as xgb
from catboost import CatBoostRegressor

from config import BEST_PREFIX, CACHE_DIR, MODELS_BUCKET, S3_REGION
from models.features import build_feature_pipeline, prepare_timeline

logger = logging.getLogger(__name__)

type LoadedModel = xgb.XGBRegressor | list[lgb.Booster] | CatBoostRegressor | ort.InferenceSession


class ForecastModel:
    """One model family (xgboost, lightgbm, catboost or ridge) for one pollutant."""

    def __init__(self, folder: Path, entry: dict, metadata: dict) -> None:
        self.family: str = entry["family"]
        self.pollutant: str = entry["pollutant"]
        self.approach: str = entry["approach"]  # "delta" = the model predicts the change, not the concentration
        self.horizons: list[int] = metadata["horizons_h"]
        self.feature_columns: list[str] = metadata["feature_columns"]
        self.model = get_model(self.family, [folder / name for name in entry["native_files"]])

    def predict(self, raw: pd.DataFrame) -> pd.DataFrame:
        """Forecast from the last hour with a measurement. One row per horizon."""
        timeline, features = make_features(raw, self.feature_columns)

        measured = timeline[self.pollutant].dropna()
        if measured.empty:
            logger.warning("No %s measurement in the data, no %s forecast for it", self.pollutant, self.family)
            return pd.DataFrame()
        last_hour: pd.Timestamp = measured.index[-1]
        X = features.loc[[last_hour]]

        values = get_predictions(self.model, X.to_numpy(dtype=np.float32)).reshape(-1)  # one value per horizon
        if self.approach == "delta":
            values = values + X[self.pollutant].iloc[0]  # add the current concentration back
        values = np.clip(values, 0, None)  # a concentration is never below 0

        return pd.DataFrame(
            {
                "pollutant": self.pollutant,
                "model": self.family,
                "issued_at": last_hour,
                "horizon_h": self.horizons,
                "target_time": [last_hour + pd.Timedelta(hours=h) for h in self.horizons],
                "prediction": values,
            }
        )

    def __repr__(self) -> str:
        return f"ForecastModel({self.family}, {self.pollutant}, {self.approach})"


def make_features(raw: pd.DataFrame, feature_columns: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """raw = prediction_data.parquet (one row per hour, measured_at in UTC)
    -> (hourly timeline indexed by measured_at, features in the column order the models were trained on)."""
    timeline = prepare_timeline(raw)  # sorts, indexes by measured_at, checks the hours are continuous
    pipeline = build_feature_pipeline(cyclic_calendar="hour_sin" in feature_columns)
    features = pipeline.fit_transform(timeline)  # the transformers learn nothing, fit only records the column names

    missing = [column for column in feature_columns if column not in features.columns]
    if missing:
        raise ValueError(f"the pipeline does not produce {len(missing)} training column(s), e.g. {missing[:5]}")
    return timeline, features[feature_columns]


# ---------------------------------------------------------------- XGBoost: one model predicts every horizon


def get_xgboost_model(path: Path) -> xgb.XGBRegressor:
    model = xgb.XGBRegressor()
    model.load_model(str(path))
    logger.info("Loaded the xgboost model from %s", path.name)
    return model


def get_xgboost_predictions(model: xgb.XGBRegressor, X: np.ndarray) -> np.ndarray:
    predictions = model.predict(X)  # [rows, horizons]
    return np.asarray(predictions, dtype=np.float64)


# ---------------------------------------------------------------- LightGBM: one model per horizon


def get_lightgbm_model(paths: list[Path]) -> list[lgb.Booster]:
    """LightGBM predicts one value per model, so the notebook saves one file per horizon."""
    boosters = []
    for path in paths:
        boosters.append(lgb.Booster(model_file=str(path)))
    logger.info("Loaded %s lightgbm models, one per horizon", len(boosters))
    return boosters


def get_lightgbm_predictions(boosters: list[lgb.Booster], X: np.ndarray) -> np.ndarray:
    """Each booster gives one horizon [rows]; side by side they make [rows, horizons].
    The columns come out in the order of native_files in metadata.json, which must be the horizon order."""
    columns = []
    for booster in boosters:
        columns.append(booster.predict(X))
    return np.column_stack(columns)


# ---------------------------------------------------------------- CatBoost: one model predicts every horizon


def get_catboost_model(path: Path) -> CatBoostRegressor:
    model = CatBoostRegressor()
    model.load_model(str(path))
    logger.info("Loaded the catboost model from %s", path.name)
    return model


def get_catboost_predictions(model: CatBoostRegressor, X: np.ndarray) -> np.ndarray:
    predictions = model.predict(X)  # [rows, horizons]
    return np.asarray(predictions, dtype=np.float64)


# ---------------------------------------------------------------- Ridge: one ONNX graph


def get_ridge_model(path: Path) -> ort.InferenceSession:
    """The graph holds median imputation + standardisation + ridge, so the scikit-learn version does not matter."""
    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    logger.info("Loaded the ridge ONNX graph from %s", path.name)
    return session


def get_ridge_predictions(session: ort.InferenceSession, X: np.ndarray) -> np.ndarray:
    """The graph takes float32. run(None, ...) returns every output of the graph; the first is the prediction."""
    input_name = session.get_inputs()[0].name
    outputs = session.run(None, {input_name: X.astype(np.float32)})
    return np.asarray(outputs[0], dtype=np.float64)


# ---------------------------------------------------------------- pick the function for a model


def get_model(family: str, paths: list[Path]) -> LoadedModel:
    """Reads the model files of one family."""
    if family == "xgboost":
        return get_xgboost_model(paths[0])
    if family == "lightgbm":
        return get_lightgbm_model(paths)
    if family == "catboost":
        return get_catboost_model(paths[0])
    if family == "ridge":
        return get_ridge_model(paths[0])
    raise ValueError(f"unknown model family: {family}")


def get_predictions(model: LoadedModel, X: np.ndarray) -> np.ndarray:
    """Runs a model from get_model() on the features [rows, columns]. Returns float64 predictions [rows, horizons].
    Picks by the type of the loaded model: once loaded, the model itself says which family it is."""
    if isinstance(model, xgb.XGBRegressor):
        return get_xgboost_predictions(model, X)
    if isinstance(model, list):
        return get_lightgbm_predictions(model, X)
    if isinstance(model, CatBoostRegressor):
        return get_catboost_predictions(model, X)
    if isinstance(model, ort.InferenceSession):
        return get_ridge_predictions(model, X)
    raise TypeError(f"not a model from get_model(): {type(model).__name__}")


def load_models(folder: Path | None = None) -> list[ForecastModel]:
    """All models in model_best/ (downloaded from S3). `folder` = a local folder with metadata.json and the model files."""
    if folder is None:
        folder = download_best_models()
    metadata = json.loads((folder / "metadata.json").read_text())
    models = [ForecastModel(folder, entry, metadata) for entry in metadata["models"].values()]
    logger.info("Loaded %s models from %s", len(models), folder)
    return models


def download_best_models() -> Path:
    """Downloads model_best/ to model_cache/model_best/<run_id>/ and returns that folder.
    The notebook replaces files in model_best/ under the same names, so the cache is kept per run_id of metadata.json:
    a new run_id means a new folder, otherwise the files already there are not downloaded again."""
    s3 = boto3.client("s3", region_name=S3_REGION)
    metadata_bytes = s3.get_object(Bucket=MODELS_BUCKET, Key=f"{BEST_PREFIX}/metadata.json")["Body"].read()
    metadata = json.loads(metadata_bytes)

    folder = CACHE_DIR / BEST_PREFIX / metadata["run_id"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "metadata.json").write_bytes(metadata_bytes)

    for entry in metadata["models"].values():
        for name in entry["native_files"]:
            target = folder / name
            if not target.exists() or target.stat().st_size == 0:
                logger.info("Downloading %s", name)
                s3.download_file(MODELS_BUCKET, f"{BEST_PREFIX}/{name}", str(target))
    logger.info("model_best (run %s) is in %s", metadata["run_id"], folder)
    return folder
