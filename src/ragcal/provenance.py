"""Provenance: which code and which config produced a result.

PLAN.md §3 requires every result to carry the git SHA and a config hash. Both are
computed here so that every experiment runner records them the same way.
"""

import hashlib
import json
import subprocess
from pathlib import Path

from pydantic import BaseModel

UNKNOWN_SHA = "unknown"


def config_hash(config: BaseModel) -> str:
    """SHA-256 hex digest of the *resolved* config.

    The hash is taken over the validated model, serialised as canonical JSON (sorted
    keys, no whitespace), not over the bytes of the YAML file. Consequences:

    * comments, formatting and key order do not change the hash;
    * a default written out explicitly hashes the same as the default left implicit;
    * changing a default *in code* changes the hash of every config relying on it,
      which is correct: the effective experiment changed although the file did not.
    """
    canonical = json.dumps(config.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def git_sha(repo_dir: str | Path | None = None) -> str:
    """Commit SHA of the code, with a ``-dirty`` suffix if the tree has local changes.

    A result produced from a dirty tree cannot be reproduced from the SHA alone, so
    the suffix is part of the returned string and cannot be dropped by accident.
    Untracked files that are not git-ignored count as dirty: a new, uncommitted
    module can change a result just as an edit can.

    Returns ``"unknown"`` when the code is not in a git checkout or git is missing.
    ``repo_dir`` defaults to the directory of this package.
    """
    cwd = Path(repo_dir) if repo_dir is not None else Path(__file__).resolve().parent
    sha = _git("rev-parse", "HEAD", cwd=cwd)
    if sha is None:
        return UNKNOWN_SHA
    status = _git("status", "--porcelain", cwd=cwd)
    clean = status == ""  # None (git failed) is treated as dirty: don't claim cleanliness
    return sha if clean else f"{sha}-dirty"


def _git(*args: str, cwd: Path) -> str | None:
    """Run a git command and return its stdout, or ``None`` if it fails."""
    try:
        result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip()
