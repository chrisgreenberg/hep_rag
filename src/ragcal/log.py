"""Logging setup.

Modules get their logger the standard way, ``logger = logging.getLogger(__name__)``;
entry points (scripts, the API) call :func:`setup_logging` once at start-up.
"""

import logging
import sys

LOG_FORMAT = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"
DATE_FORMAT = "%Y-%m-%dT%H:%M:%S"


def setup_logging(level: int | str = "INFO") -> None:
    """Configure the root logger to write to stderr.

    Logs go to stderr so that stdout carries only results: a script's output can be
    piped into a file or another tool without log lines mixed in.

    Safe to call more than once: ``force=True`` replaces the handlers installed by an
    earlier call instead of adding a second one (which would print every line twice).
    """
    logging.basicConfig(
        level=level, format=LOG_FORMAT, datefmt=DATE_FORMAT, stream=sys.stderr, force=True
    )
