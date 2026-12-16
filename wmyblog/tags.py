"""Read and update the local tag table."""

from __future__ import annotations

import pandas as pd

from .config import Paths
from .storage import read_pickle, write_pickle

TAG_COLUMNS = ["md5", "tag"]


def load_tags(paths: Paths) -> pd.DataFrame:
    if paths.tag_file.exists():
        return read_pickle(paths.tag_file)
    return pd.DataFrame(columns=TAG_COLUMNS)


def update_tag(paths: Paths, md5: str, tag: str) -> pd.DataFrame:
    """Set a tag for a key, updating every existing row for that key."""

    tags = load_tags(paths)
    matches = tags["md5"] == md5
    if matches.any():
        tags.loc[matches, "tag"] = tag
    else:
        tags = pd.concat(
            [tags, pd.DataFrame([{"md5": md5, "tag": tag}])],
            ignore_index=True,
        )
    write_pickle(tags, paths.tag_file)
    return tags
