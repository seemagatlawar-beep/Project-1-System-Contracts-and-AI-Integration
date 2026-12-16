"""Logging: console plus evidence/run_log.txt. Masks secrets, never logs request text."""
import logging
import os
from pathlib import Path

SECRET_NAMES = ["OPENAI_API_KEY", "LINEAR_API_KEY", "TALLY_API_KEY"]


class RedactSecrets(logging.Filter):
    def filter(self, record):
        message = record.getMessage()
        for name in SECRET_NAMES:
            value = os.getenv(name)
            if value:
                message = message.replace(value, "[redacted]")
        record.msg, record.args = message, ()
        return True


def setup_logging(log_path="evidence/run_log.txt"):
    logger = logging.getLogger("intake")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    logger.propagate = False
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    for handler in (logging.StreamHandler(), logging.FileHandler(log_path, encoding="utf-8")):
        handler.setFormatter(formatter)
        handler.addFilter(RedactSecrets())
        logger.addHandler(handler)
    return logger