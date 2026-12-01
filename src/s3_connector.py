import logging

import duckdb
import pandas as pd

from config import APP_DATA, PREDICTION_DATA, UNITS_DATA, s3_con

logger = logging.getLogger(__name__)


def get_app_data(s3_con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    app_data = s3_con.sql(
        f"""
            SELECT *
            FROM read_parquet(
                '{APP_DATA}')
        """
    ).df()
    logger.info("Fetched %s app data rows from %s", len(app_data), APP_DATA)
    return app_data


def get_prediction_data(s3_con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    prediction_data = s3_con.sql(
        f"""
            SELECT *
            FROM read_parquet(
                '{PREDICTION_DATA}')
        """
    ).df()
    logger.info("Fetched %s prediction data rows from %s", len(prediction_data), PREDICTION_DATA)
    return prediction_data


def get_units(s3_con: duckdb.DuckDBPyConnection) -> dict[str, str]:
    units = s3_con.sql(f"SELECT column_name, unit FROM read_parquet('{UNITS_DATA}')").fetchall()
    logger.info("Fetched %s units from %s", len(units), UNITS_DATA)
    return dict(units)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(get_app_data(s3_con))
    print(get_prediction_data(s3_con))
