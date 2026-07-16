"""Minimal project ``.env`` loader without an external dependency."""

from __future__ import annotations

import os
import re
from pathlib import Path


PROJECT_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
_ENV_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def load_project_env(path: Path = PROJECT_ENV_PATH) -> None:
    """Load simple KEY=VALUE entries while preserving existing environment values."""

    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return
    except OSError as exc:
        raise ValueError(f"could not read environment file: {path}") from exc

    for line_number, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            raise ValueError(f"{path}:{line_number} must use KEY=VALUE format")

        name, value = line.split("=", 1)
        name = name.strip()
        value = value.strip()
        if not _ENV_NAME.fullmatch(name):
            raise ValueError(f"{path}:{line_number} has an invalid variable name")
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]

        os.environ.setdefault(name, value)
