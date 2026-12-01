from pathlib import Path

import pytest
from pydantic import ValidationError

from ragcal.config import ConfigError, ExperimentConfig, Settings, StrictModel, load_config


def write_yaml(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "experiment.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_loads_a_valid_experiment_config(tmp_path: Path) -> None:
    path = write_yaml(tmp_path, "name: baseline\nseed: 7\n")

    config = load_config(path, ExperimentConfig)

    assert config == ExperimentConfig(name="baseline", seed=7)


def test_unknown_key_is_an_error(tmp_path: Path) -> None:
    # `sede` is a typo for `seed`. It must not be dropped silently.
    path = write_yaml(tmp_path, "name: baseline\nseed: 7\nsede: 8\n")

    with pytest.raises(ConfigError, match="sede"):
        load_config(path, ExperimentConfig)


def test_duplicate_key_is_an_error(tmp_path: Path) -> None:
    # Plain PyYAML would keep the last value (8) without complaint.
    path = write_yaml(tmp_path, "name: baseline\nseed: 7\nseed: 8\n")

    with pytest.raises(ConfigError, match="duplicate key 'seed'"):
        load_config(path, ExperimentConfig)


def test_duplicate_key_in_a_nested_mapping_is_an_error(tmp_path: Path) -> None:
    class Outer(StrictModel):
        inner: dict[str, int]

    path = write_yaml(tmp_path, "inner:\n  k: 1\n  k: 2\n")

    with pytest.raises(ConfigError, match="duplicate key 'k'"):
        load_config(path, Outer)


def test_yaml_merge_keys_still_work(tmp_path: Path) -> None:
    # `<<` merges an anchored mapping; overriding one of its keys is legitimate.
    class Outer(StrictModel):
        base: dict[str, int]
        derived: dict[str, int]

    path = write_yaml(tmp_path, "base: &b {k: 1, m: 2}\nderived:\n  <<: *b\n  k: 10\n")

    config = load_config(path, Outer)

    assert config.derived == {"k": 10, "m": 2}


def test_seed_is_required(tmp_path: Path) -> None:
    path = write_yaml(tmp_path, "name: baseline\n")

    with pytest.raises(ConfigError, match="seed"):
        load_config(path, ExperimentConfig)


@pytest.mark.parametrize("seed", [-1, 2**32])
def test_seed_outside_the_numpy_range_is_an_error(tmp_path: Path, seed: int) -> None:
    path = write_yaml(tmp_path, f"name: baseline\nseed: {seed}\n")

    with pytest.raises(ConfigError, match="seed"):
        load_config(path, ExperimentConfig)


def test_wrong_type_is_an_error(tmp_path: Path) -> None:
    path = write_yaml(tmp_path, "name: baseline\nseed: seven\n")

    with pytest.raises(ConfigError, match="seed"):
        load_config(path, ExperimentConfig)


@pytest.mark.parametrize("text", ["- a\n- b\n", "just a string\n", ""])
def test_top_level_must_be_a_mapping(tmp_path: Path, text: str) -> None:
    path = write_yaml(tmp_path, text)

    with pytest.raises(ConfigError, match="expected a mapping"):
        load_config(path, ExperimentConfig)


def test_invalid_yaml_error_names_the_file(tmp_path: Path) -> None:
    path = write_yaml(tmp_path, "name: [unclosed\n")

    with pytest.raises(ConfigError, match=r"experiment\.yaml: invalid YAML"):
        load_config(path, ExperimentConfig)


def test_validation_error_names_the_file(tmp_path: Path) -> None:
    path = write_yaml(tmp_path, "name: baseline\nseed: seven\n")

    with pytest.raises(ConfigError, match=r"experiment\.yaml"):
        load_config(path, ExperimentConfig)


def test_missing_file_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "absent.yaml", ExperimentConfig)


def test_scientific_notation_without_a_dot_loads_as_a_float(tmp_path: Path) -> None:
    # PyYAML follows YAML 1.1 and reads `2e-5` (no dot) as the *string* "2e-5".
    # Validation into a float field repairs that; a learning rate written the natural
    # way must not turn into a string.
    class Optim(StrictModel):
        lr: float

    path = write_yaml(tmp_path, "lr: 2e-5\n")

    assert load_config(path, Optim).lr == 2e-5


def test_config_is_immutable() -> None:
    config = ExperimentConfig(name="baseline", seed=7)

    with pytest.raises(ValidationError, match="frozen"):
        config.seed = 8  # type: ignore[misc]


def test_settings_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("RAGCAL_LOG_LEVEL", "RAGCAL_ARTIFACTS_DIR", "RAGCAL_QDRANT_URL"):
        monkeypatch.delenv(name, raising=False)

    # _env_file=None: don't let a developer's local .env leak into the test.
    settings = Settings(_env_file=None)

    assert settings.log_level == "INFO"
    assert settings.artifacts_dir == Path("artifacts")
    assert settings.qdrant_url == "http://localhost:6333"


def test_settings_read_prefixed_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAGCAL_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("RAGCAL_ARTIFACTS_DIR", "/tmp/elsewhere")

    settings = Settings(_env_file=None)

    assert settings.log_level == "DEBUG"
    assert settings.artifacts_dir == Path("/tmp/elsewhere")


def test_settings_reject_an_invalid_log_level(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAGCAL_LOG_LEVEL", "LOUD")

    with pytest.raises(ValidationError, match="log_level"):
        Settings(_env_file=None)
