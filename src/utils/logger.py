"""Centralized logging setup for the Universal Agent."""

import logging
import os
from contextvars import ContextVar
from logging.handlers import RotatingFileHandler


_LOGGER_CONFIGURED = False
_REQUEST_ID: ContextVar[str] = ContextVar("request_id", default="-")


class _RequestIdFilter(logging.Filter):
    """Inject request_id from contextvars into each log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _REQUEST_ID.get()
        return True


def set_request_id(request_id: str) -> None:
    """Set request id for the current async/task context."""
    _REQUEST_ID.set(request_id or "-")


def get_request_id() -> str:
    """Get request id for the current async/task context."""
    return _REQUEST_ID.get()


def setup_logging() -> None:
    """Configure root logger once, writing logs to logs/agent.log by default."""
    global _LOGGER_CONFIGURED
    if _LOGGER_CONFIGURED:
        return

    log_dir = os.getenv("LOG_DIR", "logs")
    log_file = os.getenv("LOG_FILE", "agent.log")
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()

    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, log_file)

    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level, logging.INFO))

    # Avoid duplicate handlers if setup is called multiple times in some environments.
    for handler in root_logger.handlers:
        if isinstance(handler, RotatingFileHandler):
            _LOGGER_CONFIGURED = True
            return

    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.addFilter(_RequestIdFilter())
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | req=%(request_id)s | %(name)s | %(message)s"
    )
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    _LOGGER_CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Get a configured logger instance."""
    setup_logging()
    return logging.getLogger(name)
