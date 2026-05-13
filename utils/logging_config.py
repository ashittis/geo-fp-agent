"""
Logging configuration for the GEO False Positive Agent.

Replaces print() for diagnostic/debug output.
Banner and production-style UI output in monitor.py still uses print().
"""

import logging
import os
import sys


def setup_logging(level: str = None) -> logging.Logger:
    """
    Configure root logger with structured format.

    Level can be set via LOG_LEVEL env var or the level parameter.
    Defaults to INFO.
    """
    log_level = level or os.getenv("LOG_LEVEL", "INFO")
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)

    formatter = logging.Formatter(
        fmt="[%(asctime)s] %(name)s %(levelname)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(numeric_level)

    # Avoid duplicate handlers on repeated calls
    if not root.handlers:
        root.addHandler(handler)

    return root


def get_logger(name: str) -> logging.Logger:
    """Get a named logger for a module."""
    return logging.getLogger(name)
