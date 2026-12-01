import hashlib
import subprocess
from pathlib import Path

import pytest

from ragcal.config import ExperimentConfig, StrictModel, load_config
from ragcal.provenance import config_hash, git_sha

# --- config_hash --------------------------------------------------------------


def test_hash_is_sha256_of_canonical_json() -> None:
    # Pins the canonical form (sorted keys, no whitespace). If this changes, every
    # hash recorded with earlier results stops matching, so it must fail loudly.
    config = ExperimentConfig(name="baseline", seed=7)

    expected = hashlib.sha256(b'{"name":"baseline","seed":7}').hexdigest()

    assert config_hash(config) == expected


def test_hash_ignores_comments_formatting_and_key_order(tmp_path: Path) -> None:
    a = tmp_path / "a.yaml"
    b = tmp_path / "b.yaml"
    a.write_text("name: baseline\nseed: 7\n", encoding="utf-8")
    b.write_text("# the baseline run\nseed:   7\n\nname: 'baseline'\n", encoding="utf-8")

    assert config_hash(load_config(a, ExperimentConfig)) == config_hash(
        load_config(b, ExperimentConfig)
    )


def test_hash_changes_when_a_value_changes() -> None:
    assert config_hash(ExperimentConfig(name="baseline", seed=7)) != config_hash(
        ExperimentConfig(name="baseline", seed=8)
    )


def test_hash_covers_defaults() -> None:
    class WithDefault(StrictModel):
        k: int = 10

    class WithOtherDefault(StrictModel):
        k: int = 20

    # Leaving a default implicit is the same experiment as writing it out ...
    assert config_hash(WithDefault()) == config_hash(WithDefault(k=10))
    # ... and changing the default in code is a different experiment.
    assert config_hash(WithDefault()) != config_hash(WithOtherDefault())


def test_hash_handles_nested_sections_and_paths() -> None:
    class Section(StrictModel):
        path: Path
        weights: tuple[float, ...]

    class Outer(StrictModel):
        section: Section

    config = Outer(section=Section(path=Path("a/b"), weights=(0.5, 0.25)))

    expected = hashlib.sha256(b'{"section":{"path":"a/b","weights":[0.5,0.25]}}').hexdigest()

    assert config_hash(config) == expected


# --- git_sha ------------------------------------------------------------------

# A fixed identity, so these tests do not depend on the user's git configuration.
GIT_TEST_CONFIG = [
    *("-c", "user.name=Test"),
    *("-c", "user.email=test@example.com"),
    *("-c", "commit.gpgsign=false"),
]


def run_git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *GIT_TEST_CONFIG, *args], cwd=repo, capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A git repository with one commit and a clean working tree."""
    run_git(tmp_path, "init", "--quiet")
    (tmp_path / "tracked.txt").write_text("v1\n", encoding="utf-8")
    run_git(tmp_path, "add", "tracked.txt")
    run_git(tmp_path, "commit", "--quiet", "-m", "initial")
    return tmp_path


def test_git_sha_of_a_clean_tree_is_the_head_commit(repo: Path) -> None:
    assert git_sha(repo) == run_git(repo, "rev-parse", "HEAD")


def test_git_sha_marks_a_modified_tree_as_dirty(repo: Path) -> None:
    head = run_git(repo, "rev-parse", "HEAD")
    (repo / "tracked.txt").write_text("v2\n", encoding="utf-8")

    assert git_sha(repo) == f"{head}-dirty"


def test_git_sha_marks_an_untracked_file_as_dirty(repo: Path) -> None:
    head = run_git(repo, "rev-parse", "HEAD")
    (repo / "new_module.py").write_text("x = 1\n", encoding="utf-8")

    assert git_sha(repo) == f"{head}-dirty"


def test_git_sha_ignores_git_ignored_files(repo: Path) -> None:
    (repo / ".gitignore").write_text("artifacts/\n", encoding="utf-8")
    run_git(repo, "add", ".gitignore")
    run_git(repo, "commit", "--quiet", "-m", "ignore artefacts")
    head = run_git(repo, "rev-parse", "HEAD")
    (repo / "artifacts").mkdir()
    (repo / "artifacts" / "index.bin").write_bytes(b"\x00")

    # Writing outputs must not make the run that wrote them look unreproducible.
    assert git_sha(repo) == head


def test_git_sha_is_unknown_outside_a_repository(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Stop git from walking up into a repository that happens to contain tmp_path.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))

    assert git_sha(tmp_path) == "unknown"


def test_git_sha_defaults_to_the_repository_containing_the_package() -> None:
    sha = git_sha()

    # In a checkout: 40 hex characters, possibly with the dirty marker.
    assert sha == "unknown" or len(sha.removesuffix("-dirty")) == 40
