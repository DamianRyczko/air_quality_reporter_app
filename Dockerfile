FROM python:3.14-slim

# UV_PYTHON_DOWNLOADS=never: use the image's Python. One downloaded by uv would land in /root, unreadable by the app user.
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir uv==0.12.5
# libgomp1: LightGBM needs it and the slim image does not have it
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .

# model_cache: warmup.py downloads the model files here, so the app user must be able to write to it
RUN useradd --create-home app && mkdir model_cache && chown app model_cache
USER app
# DuckDB's S3 extensions, installed as the app user into /home/app/.duckdb, so the task does not download them at every start
RUN .venv/bin/python -c "import duckdb; duckdb.sql('INSTALL httpfs'); duckdb.sql('INSTALL aws')"

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=3s --start-period=300s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"

# Data and model weights are not in the image: they are read from S3.
# Warm-up first (download the models), then the server. The health check only passes once the server is up.
CMD ["sh", "-c", ".venv/bin/python src/warmup.py && exec .venv/bin/streamlit run src/app.py --server.address=0.0.0.0 --server.port=8501 --server.headless=true"]
