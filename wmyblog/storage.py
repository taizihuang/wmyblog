"""Small helpers around the on-disk data formats."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

# Keep generated JSON pretty-printed so changes produce readable git diffs.
JSON_INDENT = 4


def read_pickle(path: Path) -> pd.DataFrame:
    return pd.read_pickle(path)


def write_pickle(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_pickle(path)


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(
    path: Path, data: Any, *, indent: int | None = JSON_INDENT
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=indent, ensure_ascii=False)
    write_text(path, text)


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
