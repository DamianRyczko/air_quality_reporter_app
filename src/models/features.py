"""Feature pipeline: transformers and feature config from the training notebook, keep them in step with it.

Simplified against the notebook: no convert_to_32, group_cols, fill_nan_with_zero, shift_guard_periods, min_periods
or copy options (the pipeline never changed them). Every column stays float64; ForecastModel.predict casts the
features to float32 once, so the model gets the same numbers as before.
"""
import holidays
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.pipeline import Pipeline

POLLUTANTS = ["NO2", "O3", "PM10", "PM2.5", "SO2"]
HORIZONS = [1, 2, 3, 4, 5, 6, 12, 24]
FFILL_LIMIT = 3          # max consecutive hours forward-filled in pollutant features (past -> future only)
BLH = "boundary_layer_height"
RAW_COLUMNS = POLLUTANTS + ["temperature", "relative_humidity", "atmospheric_pressure", "precipitation", "wind_speed",
                            "wind_direction", "wind_gusts", "soil_temperature", "cloud_cover", BLH]


# ----------------------------------------------------------------------------------------------------------------------
# Feature pipeline (transformers copied from the training notebook)
# ----------------------------------------------------------------------------------------------------------------------
class ForwardFillImputer(BaseEstimator, TransformerMixin):
    """Forward-fills up to `limit` consecutive NaNs in the given columns."""
    def __init__(self, columns, limit=3):
        self.columns = columns
        self.limit = limit

    def fit(self, X, y=None):
        if hasattr(X, "columns"):
            self.feature_names_in_ = X.columns
        return self

    def transform(self, X):
        if not isinstance(X, pd.DataFrame):
            raise TypeError("This transformer requires X to be a pandas DataFrame.")
        X = X.copy()
        X[self.columns] = X[self.columns].ffill(limit=self.limit)
        return X

    def get_feature_names_out(self, input_features=None):
        return list(self.feature_names_in_ if input_features is None else input_features)


class WindComponentsCreator(BaseEstimator, TransformerMixin):
    """Adds wind_u = -speed*sin(dir), wind_v = -speed*cos(dir)."""
    def __init__(self, speed_col="wind_speed", direction_col="wind_direction", prefix="wind"):
        self.speed_col = speed_col
        self.direction_col = direction_col
        self.prefix = prefix

    def fit(self, X, y=None):
        if hasattr(X, "columns"):
            self.feature_names_in_ = X.columns
        return self

    def transform(self, X):
        if not isinstance(X, pd.DataFrame):
            raise TypeError("This transformer requires X to be a pandas DataFrame.")
        X = X.copy()
        rad = np.deg2rad(X[self.direction_col])
        X[f"{self.prefix}_u"] = -X[self.speed_col] * np.sin(rad)
        X[f"{self.prefix}_v"] = -X[self.speed_col] * np.cos(rad)
        return X

    def get_feature_names_out(self, input_features=None):
        base = list(self.feature_names_in_ if input_features is None else input_features)
        return base + [f"{self.prefix}_u", f"{self.prefix}_v"]


class LagFeaturesCreator(BaseEstimator, TransformerMixin):
    """Creates lag (shift > 0) or lead (shift < 0) features from a config dict."""
    def __init__(self, lag_features):
        self.lag_features = lag_features

    def fit(self, X, y=None):
        if hasattr(X, "columns"):
            self.feature_names_in_ = X.columns
        return self

    def transform(self, X):
        if not isinstance(X, pd.DataFrame):
            raise TypeError("This transformer requires X to be a pandas DataFrame, not a numpy array.")
        new = {}
        for _, (suffix, window_size, columns) in self.lag_features.items():
            shifted = X[columns].shift(window_size)
            for col in columns:
                new[f"{col}_{suffix}"] = shifted[col]

        new = pd.DataFrame(new, index=X.index)
        X = X.drop(columns=[c for c in new.columns if c in X.columns])
        return pd.concat([X, new], axis=1)

    def get_feature_names_out(self, input_features=None):
        base = list(self.feature_names_in_ if input_features is None else input_features)
        return base + [f"{col}_{suffix}" for _, (suffix, _, columns) in self.lag_features.items() for col in columns]


class RollingFeaturesCreator(BaseEstimator, TransformerMixin):
    """Creates rolling mean/std/sum/max/min and delta features over past (default) or future (forward=True) windows."""
    def __init__(self, rolling_features, forward=False):
        self.rolling_features = rolling_features
        self.forward = forward

    def fit(self, X, y=None):
        if hasattr(X, "columns"):
            self.feature_names_in_ = X.columns
        return self

    def _one(self, s, feature_type, window_size):
        """Rolling feature for a single series."""
        if self.forward:
            # window = the next `window_size` hours: rows t+1 ... t+window_size (forecast weather)
            if feature_type == "delta":
                return s.shift(-window_size) - s
            indexer = pd.api.indexers.FixedForwardWindowIndexer(window_size=window_size)
            return s.shift(-1).rolling(window=indexer, min_periods=1).agg(feature_type)

        if feature_type == "delta":
            return s.diff(window_size)
        return s.rolling(window=window_size, min_periods=1).agg(feature_type)

    def transform(self, X):
        if not isinstance(X, pd.DataFrame):
            raise TypeError("This transformer requires X to be a pandas DataFrame, not a numpy array.")
        new = {}
        for _, (suffix, feature_type, window_size, columns) in self.rolling_features.items():
            for col in columns:
                new[f"{col}_{suffix}"] = self._one(X[col], feature_type, window_size)

        new = pd.DataFrame(new, index=X.index)
        X = X.drop(columns=[c for c in new.columns if c in X.columns])
        return pd.concat([X, new], axis=1)

    def get_feature_names_out(self, input_features=None):
        base = list(self.feature_names_in_ if input_features is None else input_features)
        return base + [f"{col}_{suffix}" for _, (suffix, _, _, columns) in self.rolling_features.items() for col in columns]


class ExpandingFeaturesCreator(BaseEstimator, TransformerMixin):
    """Running (expanding) stats that reset at the start of each local day ('D') or week ('W')."""
    def __init__(self, expanding_features, local_tz="Europe/Warsaw"):
        self.expanding_features = expanding_features
        self.local_tz = local_tz

    def fit(self, X, y=None):
        if hasattr(X, "columns"):
            self.feature_names_in_ = X.columns
        return self

    def _period_key(self, index, period):
        """Start of the local day / week each row belongs to (used as the group key)."""
        local = index.tz_localize("UTC").tz_convert(self.local_tz).tz_localize(None)
        day = local.normalize()
        if period == "D":
            return day
        if period == "W":
            return day - pd.to_timedelta(local.dayofweek, unit="D")   # Monday 00:00 local
        raise ValueError(f"period must be 'D' or 'W', got {period!r}")

    def transform(self, X):
        if not isinstance(X, pd.DataFrame):
            raise TypeError("This transformer requires X to be a pandas DataFrame, not a numpy array.")
        new = {}
        for _, (suffix, feature_type, period, columns) in self.expanding_features.items():
            key = self._period_key(X.index, period)
            for col in columns:
                values = (
                    X[col].groupby(key)
                     .expanding(min_periods=1)
                     .agg(feature_type)
                     .droplevel(0)                # drop the period key, keep measured_at
                     .reindex(X.index)
                )
                new[f"{col}_{suffix}"] = values

        new = pd.DataFrame(new, index=X.index)
        X = X.drop(columns=[c for c in new.columns if c in X.columns])
        return pd.concat([X, new], axis=1)

    def get_feature_names_out(self, input_features=None):
        base = list(self.feature_names_in_ if input_features is None else input_features)
        return base + [f"{col}_{suffix}" for _, (suffix, _, _, columns) in self.expanding_features.items() for col in columns]


class CalendarFeaturesCreator(BaseEstimator, TransformerMixin):
    """Adds calendar features from a UTC DatetimeIndex."""
    def __init__(self, local_tz="Europe/Warsaw"):
        self.local_tz = local_tz

    def fit(self, X, y=None):
        if hasattr(X, "columns"):
            self.feature_names_in_ = X.columns
        return self

    def transform(self, X):
        if not isinstance(X.index, pd.DatetimeIndex):
            raise TypeError("This transformer requires a DatetimeIndex.")
        X = X.copy()
        idx = X.index
        local = idx.tz_localize("UTC").tz_convert(self.local_tz)
        X["hour"] = idx.hour
        X["hour_local"] = local.hour
        X["dayofweek"] = local.dayofweek
        X["month"] = idx.month
        X["is_weekend"] = (local.dayofweek >= 5).astype(int)
        return X

    def get_feature_names_out(self, input_features=None):
        base = list(self.feature_names_in_ if input_features is None else input_features)
        return base + ["hour", "hour_local", "dayofweek", "month", "is_weekend"]


class CyclicCalendarFeaturesCreator(BaseEstimator, TransformerMixin):
    """Adds sin/cos encodings of the local hour (a 24 h and a 12 h wave), the local day of week and the day of year,
    so that 23:00 sits next to 00:00, Sunday next to Monday and December next to January."""
    COLUMNS = ["hour_sin", "hour_cos", "hour_sin_12h", "hour_cos_12h", "dow_sin", "dow_cos", "doy_sin", "doy_cos"]

    def __init__(self, local_tz="Europe/Warsaw"):
        self.local_tz = local_tz

    def fit(self, X, y=None):
        if hasattr(X, "columns"):
            self.feature_names_in_ = X.columns
        return self

    def transform(self, X):
        if not isinstance(X.index, pd.DatetimeIndex):
            raise TypeError("This transformer requires a DatetimeIndex.")
        X = X.copy()
        local = X.index.tz_localize("UTC").tz_convert(self.local_tz)
        hour = 2 * np.pi * local.hour.to_numpy() / 24
        dow = 2 * np.pi * local.dayofweek.to_numpy() / 7
        doy = 2 * np.pi * (local.dayofyear.to_numpy() - 1) / 365.25
        values = [np.sin(hour), np.cos(hour), np.sin(2 * hour), np.cos(2 * hour), np.sin(dow), np.cos(dow), np.sin(doy), np.cos(doy)]
        for name, value in zip(self.COLUMNS, values):
            X[name] = value
        return X

    def get_feature_names_out(self, input_features=None):
        base = list(self.feature_names_in_ if input_features is None else input_features)
        return base + list(self.COLUMNS)


class DryHoursCreator(BaseEstimator, TransformerMixin):
    """Drought index: hours since the last hour with at least `threshold` mm of rain, capped at `cap` hours.
    Uses only hours up to t. Capped so that the value is the same when the history is shorter
    (the CAMS comparison builds features from 15 days back)."""
    def __init__(self, column="precipitation", threshold=1.0, cap=240, name="dry_hours"):
        self.column = column
        self.threshold = threshold
        self.cap = cap
        self.name = name

    def fit(self, X, y=None):
        if hasattr(X, "columns"):
            self.feature_names_in_ = X.columns
        return self

    def transform(self, X):
        if not isinstance(X, pd.DataFrame):
            raise TypeError("This transformer requires X to be a pandas DataFrame.")
        X = X.copy()
        hour = np.arange(len(X), dtype=float)                  # the timeline is continuous 1 h
        rained = (X[self.column] >= self.threshold).to_numpy()  # a missing value counts as no rain
        last_rain = pd.Series(np.where(rained, hour, np.nan), index=X.index).ffill()
        X[self.name] = (hour - last_rain).clip(upper=self.cap).fillna(self.cap)   # no rain yet in the history = cap
        return X

    def get_feature_names_out(self, input_features=None):
        base = list(self.feature_names_in_ if input_features is None else input_features)
        return base + [self.name]


class StagnantHoursCreator(BaseEstimator, TransformerMixin):
    """Air stagnation: how many hours in a row, up to t, the air has been stagnant, capped at `cap`.
    An hour is stagnant with weak wind, a low boundary layer and no rain: an hourly version of the
    air stagnation index (thresholds on wind, precipitation and boundary layer height). 0 = not stagnant now."""
    def __init__(self, wind_col="wind_speed", blh_col="boundary_layer_height", rain_col="precipitation",
                 wind_max=3.2, blh_max=500.0, rain_max=0.1, cap=240, name="stagnant_hours"):
        self.wind_col = wind_col
        self.blh_col = blh_col
        self.rain_col = rain_col
        self.wind_max = wind_max      # m/s (the data has wind in m/s); 3.2 m/s is the usual stagnation threshold
        self.blh_max = blh_max        # m
        self.rain_max = rain_max      # mm in the hour
        self.cap = cap
        self.name = name

    def fit(self, X, y=None):
        if hasattr(X, "columns"):
            self.feature_names_in_ = X.columns
        return self

    def transform(self, X):
        if not isinstance(X, pd.DataFrame):
            raise TypeError("This transformer requires X to be a pandas DataFrame.")
        X = X.copy()
        hour = np.arange(len(X), dtype=float)                  # the timeline is continuous 1 h
        stagnant = (
            (X[self.wind_col] < self.wind_max)
            & (X[self.blh_col] < self.blh_max)
            & (X[self.rain_col].fillna(0) < self.rain_max)     # missing rain = no rain, as in DryHoursCreator
        ).to_numpy()                                           # missing wind or BLH = not stagnant
        last_break = pd.Series(np.where(stagnant, np.nan, hour), index=X.index).ffill()   # last hour that was NOT stagnant
        X[self.name] = (hour - last_break).clip(upper=self.cap).fillna(self.cap)
        return X

    def get_feature_names_out(self, input_features=None):
        base = list(self.feature_names_in_ if input_features is None else input_features)
        return base + [self.name]


class HolidayFeaturesCreator(BaseEstimator, TransformerMixin):
    """Public holidays by the local date: is_holiday (the day of t), is_holiday_tomorrow, and is_bridge_day,
    a working day between two days off (e.g. Friday after a Thursday holiday), which many people take off."""
    COLUMNS = ["is_holiday", "is_holiday_tomorrow", "is_bridge_day"]

    def __init__(self, country="PL", local_tz="Europe/Warsaw"):
        self.country = country
        self.local_tz = local_tz

    def fit(self, X, y=None):
        if hasattr(X, "columns"):
            self.feature_names_in_ = X.columns
        return self

    def transform(self, X):
        if not isinstance(X.index, pd.DatetimeIndex):
            raise TypeError("This transformer requires a DatetimeIndex.")
        X = X.copy()
        local_day = X.index.tz_localize("UTC").tz_convert(self.local_tz).tz_localize(None).normalize()
        days = pd.date_range(local_day.min() - pd.Timedelta(days=1), local_day.max() + pd.Timedelta(days=2), freq="D")
        calendar = holidays.country_holidays(self.country, years=range(days.min().year, days.max().year + 1))
        holiday = pd.Series([day.date() in calendar for day in days], index=days)
        day_off = holiday | (days.dayofweek >= 5)
        bridge = ~day_off & day_off.shift(1, fill_value=False) & day_off.shift(-1, fill_value=False)
        X["is_holiday"] = holiday.reindex(local_day).to_numpy().astype(int)
        X["is_holiday_tomorrow"] = holiday.reindex(local_day + pd.Timedelta(days=1)).to_numpy().astype(int)
        X["is_bridge_day"] = bridge.reindex(local_day).to_numpy().astype(int)
        return X

    def get_feature_names_out(self, input_features=None):
        base = list(self.feature_names_in_ if input_features is None else input_features)
        return base + list(self.COLUMNS)


LAG_FEATURES = {
    "lag_1h":   ("lag_1h",   1,   POLLUTANTS),
    "lag_2h":   ("lag_2h",   2,   POLLUTANTS),
    "lag_3h":   ("lag_3h",   3,   POLLUTANTS),
    "lag_6h":   ("lag_6h",   6,   POLLUTANTS),
    "lag_12h":  ("lag_12h",  12,  POLLUTANTS),
    "lag_24h":  ("lag_24h",  24,  POLLUTANTS),
    "lag_168h": ("lag_168h", 168, POLLUTANTS),   # same hour last week
}

ROLLING_FEATURES = {
    "mean_3h":   ("roll_mean_3h",  "mean",  3,  POLLUTANTS),
    "mean_6h":   ("roll_mean_6h",  "mean",  6,  POLLUTANTS),
    "mean_24h":  ("roll_mean_24h", "mean",  24, POLLUTANTS),
    "std_24h":   ("roll_std_24h",  "std",   24, POLLUTANTS),
    "delta_3h":  ("delta_3h",      "delta", 3,  POLLUTANTS),   # trend over last 3 h
    "delta_24h": ("delta_24h",     "delta", 24, POLLUTANTS),   # trend over last day
    "max_24h":   ("roll_max_24h",  "max",   24, POLLUTANTS),   # peak in last day
    "min_24h":   ("roll_min_24h",  "min",   24, POLLUTANTS),   # background level in last day
    # past weather
    "rain_6h":   ("roll_sum_6h",   "sum",   6,  ["precipitation"]),
    "rain_24h":  ("roll_sum_24h",  "sum",   24, ["precipitation"]),
    "met_6h":    ("roll_mean_6h",  "mean",  6,  ["wind_speed", "boundary_layer_height"]),
    "met_d24h":  ("delta_24h",     "delta", 24, ["temperature", "atmospheric_pressure"]),
}

EXPANDING_FEATURES = {
    "today_mean": ("today_mean", "mean", "D", POLLUTANTS),         # since local midnight
    "today_max":  ("today_max",  "max",  "D", POLLUTANTS),
    "week_mean":  ("week_mean",  "mean", "W", POLLUTANTS),         # since Monday 00:00 local
    "today_rain": ("today_sum",  "sum",  "D", ["precipitation"]),  # rain since midnight
}

FORECAST_WEATHER = [
    "temperature", "relative_humidity", "atmospheric_pressure", "precipitation",
    "wind_speed", "wind_u", "wind_v", "cloud_cover", "boundary_layer_height",
]
# negative shift = value from row t+h = forecast valid at t+h
LEAD_FEATURES = {f"lead_{h}h": (f"lead_{h}h", -h, FORECAST_WEATHER) for h in HORIZONS}

# windows over the forecast hours t+1 ... t+window (used with forward=True)
FORECAST_ROLLING_FEATURES = {
    "next_mean_6h":  ("next_mean_6h",  "mean", 6,  ["wind_speed", "temperature", "boundary_layer_height"]),
    "next_mean_24h": ("next_mean_24h", "mean", 24, ["wind_speed", "temperature", "boundary_layer_height"]),
    "next_min_6h":   ("next_min_6h",   "min",  6,  ["boundary_layer_height"]),
    "next_min_24h":  ("next_min_24h",  "min",  24, ["boundary_layer_height"]),
    "next_rain_6h":  ("next_sum_6h",   "sum",  6,  ["precipitation"]),
    "next_rain_24h": ("next_sum_24h",  "sum",  24, ["precipitation"]),
}

# new features, can be switched off one by one to see what each of them changes
USE_STAGNATION = True    # stagnant_hours
USE_HOLIDAYS = True      # is_holiday, is_holiday_tomorrow, is_bridge_day


def build_feature_pipeline(cyclic_calendar=True):
    steps = [
        ("impute",   ForwardFillImputer(POLLUTANTS, limit=FFILL_LIMIT)),
        ("wind",     WindComponentsCreator()),
        ("lags",     LagFeaturesCreator(LAG_FEATURES)),
        ("rolling",  RollingFeaturesCreator(ROLLING_FEATURES)),
        ("expanding", ExpandingFeaturesCreator(EXPANDING_FEATURES)),
        ("dry_hours", DryHoursCreator()),
        ("leads",    LagFeaturesCreator(LEAD_FEATURES)),
        ("forecast_windows", RollingFeaturesCreator(FORECAST_ROLLING_FEATURES, forward=True)),
        ("calendar", CalendarFeaturesCreator()),
    ]
    if cyclic_calendar:
        steps.append(("cyclic_calendar", CyclicCalendarFeaturesCreator()))
    if USE_STAGNATION:
        steps.append(("stagnation", StagnantHoursCreator()))
    if USE_HOLIDAYS:
        steps.append(("holidays", HolidayFeaturesCreator()))
    return Pipeline(steps)


def prepare_timeline(df):
    """Sort, index by measured_at (UTC, tz-naive), check the hourly timeline, keep the model columns."""
    df = df.copy()
    ts = pd.to_datetime(df["measured_at"])
    if ts.dt.tz is not None:
        ts = ts.dt.tz_convert("UTC").dt.tz_localize(None)
    df["measured_at"] = ts
    df = df.sort_values("measured_at").set_index("measured_at")
    if not df.index.is_unique:
        raise ValueError("duplicate measured_at values")
    if not (df.index.to_series().diff().dropna() == pd.Timedelta("1h")).all():
        raise ValueError("timeline is not continuous 1 h")
    return df[RAW_COLUMNS].astype(float)
