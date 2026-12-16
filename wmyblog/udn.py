"""Download comments and updated article pages from UDN."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

from .comments import update_comment_records
from .config import (
    COMMENT_START_DATE,
    UDN_COMMENT_LIST_URL,
    UDN_COMMENT_URL,
    UDN_HEADERS,
    UNREPLIED_SINCE,
    Paths,
)
from .extractors import (
    COMMENT_SOURCE_COLUMNS,
    extract_article,
    extract_comments,
)
from .http import create_session, get
from .storage import read_pickle, write_pickle

LOGGER = logging.getLogger(__name__)


def _open_session(
    session: requests.Session | None, proxy: str | None
) -> tuple[requests.Session, bool]:
    if session is not None:
        return session, False
    return create_session(UDN_HEADERS, proxy=proxy), True


def get_comment_ids(
    session: requests.Session,
    df_comment: pd.DataFrame,
    *,
    unreplied_since: str = UNREPLIED_SINCE,
) -> list[str]:
    """Articles with new comments, plus older unanswered comments."""

    response = get(session, UDN_COMMENT_LIST_URL)
    doc = BeautifulSoup(response.content, features="lxml")
    recent_ids = [
        element("a")[0]["href"].split("/")[-1]
        for element in doc.find_all("dt")
    ]

    cutoff = pd.Timestamp(unreplied_since)
    unanswered = df_comment.loc[
        (df_comment["reply"] == "")
        & (df_comment["deleted"] == False)  # noqa: E712 - pandas boolean column
        & (df_comment["comment_date"] > cutoff)
    ]
    unanswered_ids = list(unanswered["id"].drop_duplicates())

    LOGGER.info(
        "found %s recently active articles and %s unanswered articles",
        len(recent_ids),
        len(unanswered_ids),
    )
    return list(dict.fromkeys(recent_ids + unanswered_ids))


def download_comments(
    paths: Paths,
    *,
    unreplied_since: str = UNREPLIED_SINCE,
    proxy: str | None = None,
    session: requests.Session | None = None,
    delay: float = 1.0,
) -> pd.DataFrame:
    df_comment = read_pickle(paths.comment_file)
    session, own_session = _open_session(session, proxy)
    try:
        art_ids = get_comment_ids(
            session, df_comment, unreplied_since=unreplied_since
        )
        records: list[dict] = []
        for art_id in art_ids:
            url = UDN_COMMENT_URL.format(art_id=art_id)
            LOGGER.info("fetching comments for %s", art_id)
            response = get(session, url)
            doc = BeautifulSoup(response.content, features="lxml")
            records.extend(extract_comments(doc, art_id))
            if delay:
                time.sleep(delay)
    finally:
        if own_session:
            session.close()

    df_new = pd.DataFrame(records, columns=COMMENT_SOURCE_COLUMNS)
    merged = update_comment_records(
        df_comment, df_new, art_ids, start_date=COMMENT_START_DATE
    )
    write_pickle(merged, paths.comment_file)
    LOGGER.info("comment table updated (%s rows)", len(merged))
    return merged


def _download_images(
    doc: BeautifulSoup,
    html_dir: Path,
    session: requests.Session,
    *,
    timeout: float = 60,
) -> int:
    downloaded = 0
    content = doc.find(id="article_show_content")
    if content is None:
        return downloaded
    image_dir = html_dir / "img"
    for image in content.find_all("img"):
        if not image.has_attr("src"):
            continue
        src = image.attrs["src"].replace("\r", "").replace("\n", "")
        image_id = src.split("/")[-1]
        target = image_dir / image_id
        if not target.exists():
            try:
                response = session.get(src, timeout=timeout)
            except requests.RequestException as exc:
                LOGGER.warning("image %s failed: %s", src, exc)
                continue
            if response.status_code != 200:
                LOGGER.warning(
                    "image %s returned status %s; keeping remote url",
                    src,
                    response.status_code,
                )
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(response.content)
            downloaded += 1
        image.attrs["src"] = f"./img/{image_id}"
    return downloaded


def download_articles(
    paths: Paths,
    *,
    proxy: str | None = None,
    session: requests.Session | None = None,
) -> pd.DataFrame:
    """Apply saved UDN page snapshots from ``page/`` to ``article.pkl``."""

    df_article = read_pickle(paths.article_file)
    session, own_session = _open_session(session, proxy)
    records: list[dict] = []
    try:
        for page_file in sorted(paths.page_dir.glob("*.html")):
            art_id = page_file.stem
            doc = BeautifulSoup(
                page_file.read_text(encoding="utf-8"), features="lxml"
            )
            downloaded = _download_images(doc, paths.html_dir, session)
            if downloaded:
                LOGGER.info("downloaded %s images for %s", downloaded, art_id)
            records.append(extract_article(doc, art_id))
    finally:
        if own_session:
            session.close()

    if records:
        new_articles = pd.DataFrame(records)
        df_article = pd.concat([df_article, new_articles], ignore_index=True)

    df_article = (
        df_article.drop_duplicates(subset="id", keep="last")
        .sort_values("id")
        .reset_index(drop=True)
    )
    write_pickle(df_article, paths.article_file)
    LOGGER.info("article table updated (%s rows)", len(df_article))
    return df_article
