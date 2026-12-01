"""Checks on the repository itself, not on the code."""

import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_no_pdfs_are_tracked() -> None:
    # PLAN.md §3: no PDFs in the repo; ship a download script and a manifest instead.
    # `git ls-files` reads the index, so a PDF that is merely staged is caught too.
    result = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO_ROOT, capture_output=True, text=True
    )
    if result.returncode != 0:
        pytest.skip("not a git checkout")

    pdfs = [path for path in result.stdout.split("\0") if path.lower().endswith(".pdf")]

    assert pdfs == []
