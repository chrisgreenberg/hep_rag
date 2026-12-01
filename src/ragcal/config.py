"""Configuration: machine settings (environment) and experiment configs (YAML).

Two kinds of configuration are kept apart on purpose:

* :class:`Settings` describes *this machine*: where artefacts go, where services
  listen, how verbose the logs are. It is read from ``RAGCAL_*`` environment
  variables or a local ``.env`` file. It must never change a result, so it is not
  part of the config hash.
* :class:`ExperimentConfig` (and the sections later phases add to it) holds
  everything that *determines a result*. There is one YAML file per experiment,
  loaded with :func:`load_config` and hashed with
  :func:`ragcal.provenance.config_hash`.

Experiment configs are validated strictly: an unknown key, a duplicated key or a
value of the wrong type is an error, never a silent fallback to a default. A typo in
a config file should stop the run, not quietly produce a different experiment.
"""

from collections.abc import Hashable
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

MERGE_TAG = "tag:yaml.org,2002:merge"


class Settings(BaseSettings):
    """Machine-level settings, from ``RAGCAL_*`` environment variables or ``.env``."""

    model_config = SettingsConfigDict(env_prefix="RAGCAL_", env_file=".env", extra="ignore")

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    # Root for everything regenerable (downloads, indexes, checkpoints). Git-ignored.
    artifacts_dir: Path = Path("artifacts")
    qdrant_url: str = "http://localhost:6333"


class StrictModel(BaseModel):
    """Base class for config sections: unknown keys are errors, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ExperimentConfig(StrictModel):
    """Fields every experiment has. Later phases add sections (chunking, retrieval, ...)."""

    name: str = Field(min_length=1)
    # Required, with no default: every experiment states its seed explicitly.
    # The range is what numpy's legacy global seeding accepts.
    seed: int = Field(ge=0, lt=2**32)


class ConfigError(ValueError):
    """A config file is malformed or fails validation."""


class _UniqueKeyLoader(yaml.SafeLoader):
    """``SafeLoader`` that rejects duplicate mapping keys.

    Plain PyYAML keeps the last occurrence without a word, so a key repeated further
    down a long file would override the first one unnoticed.
    """

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Hashable, Any]:
        seen: set[Hashable] = set()
        for key_node, _ in node.value:
            # `<<` merge keys may repeat and are expanded by the parent class.
            if not isinstance(key_node, yaml.ScalarNode) or key_node.tag == MERGE_TAG:
                continue
            key = self.construct_object(key_node)
            if key in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f"duplicate key {key!r}", key_node.start_mark
                )
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def load_config[T: BaseModel](path: str | Path, model: type[T]) -> T:
    """Read a YAML file and validate it against ``model``.

    Raises :class:`ConfigError`, naming the file, if the YAML is invalid, is not a
    mapping at the top level, or does not match the model.
    """
    path = Path(path)
    try:
        # Safe despite not being `safe_load`: _UniqueKeyLoader subclasses SafeLoader.
        raw = yaml.load(path.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader)
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path}: invalid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: expected a mapping at the top level, got {type(raw).__name__}")
    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(f"{path}: {exc}") from exc
