"""Download Wang Meng-yuan's Guancha comment threads."""

from __future__ import annotations

import json
import logging

import pandas as pd

from .config import GUANCHA_COMMENTS_URL, GUANCHA_HEADERS, GUANCHA_PAGES, Paths
from .extractors import extract_guancha_comments
from .http import Downloader
from .storage import read_pickle, write_pickle

LOGGER = logging.getLogger(__name__)

GUANCHA_COLUMNS = [
    "comment",
    "reply",
    "nickname",
    "comment_date",
    "first_reply_date",
    "latest_reply_date",
    "id",
    "url",
    "md5",
    "deleted",
    "tag",
]


def merge_guancha_frames(
    fresh: pd.DataFrame, current: pd.DataFrame
) -> pd.DataFrame:
    """Merge fresh Guancha rows, keeping stored tags and older extras."""

    if not current.empty and "tag" in current.columns:
        old_tags = (
            current.drop_duplicates("first_reply_date", keep="first")
            .set_index("first_reply_date")["tag"]
            .to_dict()
        )
        missing_tag = fresh["tag"].eq("")
        fresh.loc[missing_tag, "tag"] = fresh.loc[
            missing_tag, "first_reply_date"
        ].map(old_tags).fillna("")

    # Fresh rows win on duplicate timestamps; rows that vanished upstream are
    # retained (the same way the comment archive keeps old comments).
    merged = pd.concat([fresh, current], ignore_index=True)
    merged = merged.drop_duplicates("first_reply_date", keep="first")
    return merged.sort_values(
        "first_reply_date", ascending=False
    ).reset_index(drop=True)


def download_guancha(
    paths: Paths, *, proxy: str | None = None
) -> pd.DataFrame:
    urls = [
        GUANCHA_COMMENTS_URL.format(page=page) for page in GUANCHA_PAGES
    ]
    raw = Downloader(
        urls,
        paths.guancha_raw_file,
        headers=GUANCHA_HEADERS,
        proxy=proxy,
        delay=1,
        override=True,
    ).run(concurrency=1)

    records: list[dict] = []
    for row in raw.itertuples(index=False):
        if row.status != 200:
            LOGGER.warning("skipping failed Guancha page %s", row.url)
            continue
        try:
            payload = json.loads(row.response)
        except (TypeError, ValueError) as exc:
            LOGGER.warning("invalid Guancha response %s: %s", row.url, exc)
            continue
        records.extend(extract_guancha_comments(payload))

    fresh = pd.DataFrame(records, columns=GUANCHA_COLUMNS)
    fresh = fresh.sort_values(
        "first_reply_date", ascending=False
    ).reset_index(drop=True)

    current = read_pickle(paths.guancha_file)
    merged = merge_guancha_frames(fresh, current)
    write_pickle(merged, paths.guancha_file)
    LOGGER.info("Guancha comment table updated (%s rows)", len(merged))
    return merged
