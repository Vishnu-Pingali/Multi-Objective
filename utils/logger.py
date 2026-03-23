"""
logger.py
Centralized logging configuration for SpaceNet Navigator.
"""

import logging
import sys


def setup_logger(name: str = "spacenet", level: int = logging.DEBUG) -> logging.Logger:
    """Configure and return the application logger."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(level)
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    fmt = logging.Formatter(
        "[%(asctime)s] %(levelname)s  %(name)s › %(message)s",
        datefmt="%H:%M:%S",
    )
    handler.setFormatter(fmt)
    logger.addHandler(handler)
    return logger


log = setup_logger()
