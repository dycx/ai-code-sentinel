"""
Configuration management with YAML and env var support.
"""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml


def _resolve_env_vars(value: str) -> str:
    """Replace ${VAR} patterns with environment variable values."""
    pattern = r"\$\{([^}]+)\}"
    return re.sub(
        pattern,
        lambda m: os.environ.get(m.group(1), m.group(0)),
        value,
    )


def load_config(config_path: str = "sentinel.yaml") -> dict:
    """Load and resolve configuration from YAML file."""
    path = Path(config_path)
    if not path.exists():
        return {}

    with open(path) as f:
        raw = yaml.safe_load(f)

    return _resolve_nested(raw)


def _resolve_nested(obj):
    """Recursively resolve environment variables in config."""
    if isinstance(obj, str):
        return _resolve_env_vars(obj)
    if isinstance(obj, dict):
        return {k: _resolve_nested(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_resolve_nested(item) for item in obj]
    return obj
