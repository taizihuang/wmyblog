"""Read and update the local tag table."""

from __future__ import annotations

import datetime
import html
from urllib.parse import quote

import pandas as pd

from .config import TZ, Paths
from .storage import read_pickle, write_pickle

TAG_COLUMNS = ["md5", "tag", "created_date"]


def render_tag_control(tag_str: object, md5: object) -> str:
    """Render a tag bar with search pills and an edit-mode input."""

    tag_text = str(tag_str or "")
    md5_text = str(md5 or "")
    parts = [
        part.strip()
        for part in tag_text.split("/")
        if part.strip() and part.strip() != "empty"
    ]
    safe_tag = html.escape(tag_text, quote=True)
    safe_md5 = html.escape(md5_text, quote=True)
    if parts:
        pills = "".join(
            f'<a class="tag-pill" '
            f'href="../search/?include={quote(part, safe="")}">'
            f"{html.escape(part)}</a>"
            for part in parts
        )
    else:
        pills = '<span class="tag-pill tag-pill-empty">未分类</span>'
    return (
        f'<span class="tag with-pills" data-md5="{safe_md5}" '
        f'data-tag="{safe_tag}">'
        f'<span class="tag-pills">{pills}</span>'
        f'<input type="search" class="tag-edit-input" '
        f'value="{safe_tag}" data-md5="{safe_md5}" '
        f'onkeydown="enter(event,$(this))"></span>'
    )


def _now() -> pd.Timestamp:
    return pd.Timestamp(datetime.datetime.now(TZ).replace(tzinfo=None))


def _ensure_created_date(tags: pd.DataFrame) -> pd.DataFrame:
    if "created_date" not in tags.columns:
        tags = tags.copy()
        tags["created_date"] = _now()
    elif tags["created_date"].isna().any():
        tags = tags.copy()
        tags.loc[tags["created_date"].isna(), "created_date"] = _now()
    return tags


def load_tags(paths: Paths) -> pd.DataFrame:
    if paths.tag_file.exists():
        tags = read_pickle(paths.tag_file)
    else:
        tags = pd.DataFrame(columns=TAG_COLUMNS)
    return _ensure_created_date(tags)


def migrate_tags(paths: Paths) -> pd.DataFrame:
    """Persist the local tag table with the created_date column present."""

    tags = load_tags(paths)
    write_pickle(tags, paths.tag_file)
    return tags


def update_tag(paths: Paths, md5: str, tag: str) -> pd.DataFrame:
    """Set a tag for a key, updating every existing row for that key."""

    tags = load_tags(paths)
    timestamp = _now()
    matches = tags["md5"] == md5
    if matches.any():
        tags.loc[matches, "tag"] = tag
        tags.loc[matches, "created_date"] = timestamp
    else:
        tags = pd.concat(
            [
                tags,
                pd.DataFrame(
                    [{"md5": md5, "tag": tag, "created_date": timestamp}]
                ),
            ],
            ignore_index=True,
        )
    write_pickle(tags, paths.tag_file)
    return tags
