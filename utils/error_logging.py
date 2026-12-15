import fcntl
import logging
import os
from pathlib import Path
import sys
import threading

ERROR_LOG_PATH = Path(__file__).resolve().parents[1] / "error_logs.txt"


def error_logging_enabled():
    return os.environ.get("PANDR_ERROR_LOGGING", "1") != "0"


class ProcessSafeFileHandler(logging.FileHandler):
    def emit(self, record):
        fcntl.flock(self.stream.fileno(), fcntl.LOCK_EX)
        try:
            super().emit(record)
        finally:
            fcntl.flock(self.stream.fileno(), fcntl.LOCK_UN)


def _handle_uncaught_exception(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    logging.getLogger("pandr").critical(
        "Uncaught exception",
        exc_info=(exc_type, exc_value, exc_traceback),
    )


def _handle_thread_exception(args):
    logging.getLogger("pandr").critical(
        "Uncaught exception in thread %s",
        args.thread.name,
        exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
    )


def _handle_unraisable_exception(args):
    logging.getLogger("pandr").error(
        "Unraisable exception in %r",
        args.object,
        exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
    )


def configure_error_logging(logger_name):
    logger = logging.getLogger(logger_name)
    if not error_logging_enabled():
        logger.addHandler(logging.NullHandler())
        logger.propagate = False
        return logger

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.ERROR)

    if not any(getattr(handler, "_pandr_error_log", False) for handler in root_logger.handlers):
        handler = ProcessSafeFileHandler(
            ERROR_LOG_PATH,
            mode="a",
            encoding="utf-8",
            delay=False,
        )
        handler._pandr_error_log = True
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s [%(process)d:%(threadName)s] %(name)s: %(message)s"
        ))
        root_logger.addHandler(handler)

    sys.excepthook = _handle_uncaught_exception
    if hasattr(threading, "excepthook"):
        threading.excepthook = _handle_thread_exception
    if hasattr(sys, "unraisablehook"):
        sys.unraisablehook = _handle_unraisable_exception
    return logger
