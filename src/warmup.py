"""Run before the server starts: downloads the best models (model_best/ in S3) into model_cache/.

Without it the first visitor would wait for the download. Files already in the cache (per training run) are kept.
"""

import logging
import time

from config import LOG_FORMAT
from models import download_best_models

logger = logging.getLogger("warmup")


def main() -> None:
    started = time.monotonic()
    try:
        folder = download_best_models()
    except Exception:
        logger.critical("Downloading the models failed, the server will not start", exc_info=True)
        raise
    logger.info("Models ready in %s after %.0f s", folder, time.monotonic() - started)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
    main()
