"""Structured JSON logging. One line per event, machine-parseable, extra= fields preserved."""
import json
import logging
import sys
from datetime import datetime, timezone


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        standard = logging.LogRecord("", 0, "", 0, "", (), None).__dict__.keys()
        extra = {k: v for k, v in record.__dict__.items()
                 if k not in standard and k not in ("message", "asctime")}
        return json.dumps({
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "extra": extra,
        })


def get_logger(name: str, log_file: str | None = None) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    logger.propagate = False
    h = logging.StreamHandler(sys.stdout)
    h.setFormatter(_JsonFormatter())
    logger.addHandler(h)
    if log_file:
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(_JsonFormatter())
        logger.addHandler(fh)
    return logger
