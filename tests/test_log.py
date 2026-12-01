import logging
from collections.abc import Iterator

import pytest

from ragcal.log import setup_logging


@pytest.fixture(autouse=True)
def restore_root_logger() -> Iterator[None]:
    """Put the root logger back as it was: ``setup_logging`` reconfigures it globally."""
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)


def test_logs_go_to_stderr_and_not_to_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("INFO")

    logging.getLogger("ragcal.test").info("hello")

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "INFO" in captured.err
    assert "ragcal.test: hello" in captured.err


def test_level_filters_messages(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("WARNING")

    logging.getLogger("ragcal.test").info("quiet")
    logging.getLogger("ragcal.test").warning("loud")

    err = capsys.readouterr().err
    assert "quiet" not in err
    assert "loud" in err


def test_calling_twice_does_not_duplicate_output(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("INFO")
    setup_logging("INFO")

    logging.getLogger("ragcal.test").info("once")

    assert capsys.readouterr().err.count("once") == 1
