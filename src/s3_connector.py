import duckdb
import pandas as pd

from config import APP_DATA, PREDICTION_DATA, s3_con


def get_app_data(s3_con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    app_data = s3_con.sql(
        f"""
            SELECT *
            FROM read_parquet(
                '{APP_DATA}')
        """).df()
    return app_data
    
def get_prediction_data(s3_con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    prediction_data = s3_con.sql(
            f"""
                SELECT *
                FROM read_parquet(
                    '{PREDICTION_DATA}')
            """).df()
        

    return prediction_data

if __name__ == "__main__":
    print(get_app_data(s3_con))
    print(get_prediction_data(s3_con))