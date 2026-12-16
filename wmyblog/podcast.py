"""Render the interview podcast RSS feed."""

from __future__ import annotations

import datetime
import logging

import pandas as pd
from mako.template import Template

from .config import TZ, TRANSCRIPT_DOCUMENT_URL, Paths
from .storage import read_json, read_pickle, write_json, write_text
from .transcripts import Chapter, extract_chapters, extract_script

LOGGER = logging.getLogger(__name__)

SITE_URL = "https://wmyblog.site"
CHAPTERS_VERSION = "1.2.0"


def _load_documents(paths: Paths) -> dict[str, bytes | str]:
    if not paths.transcript_file.exists():
        return {}
    frame = read_pickle(paths.transcript_file)
    documents: dict[str, bytes | str] = {}
    for row in frame.itertuples(index=False):
        documents.setdefault(row.url, row.response)
    return documents


def _episode_chapters(
    paths: Paths,
    info: dict[str, dict[str, str]],
    documents: dict[str, bytes | str],
) -> tuple[dict[str, list[Chapter]], set[str]]:
    """Extract chapters for every episode that has a transcript document."""

    chapters_by_key: dict[str, list[Chapter]] = {}
    transcript_keys: set[str] = set()
    chapters_dir = paths.podcast_dir / "chapters"
    for key, info_item in info.items():
        url = TRANSCRIPT_DOCUMENT_URL.format(doc_id=info_item["id"])
        response = documents.get(url)
        if response is None:
            LOGGER.warning(
                "transcript document for %s is missing; no chapters rendered",
                key,
            )
            continue
        transcript_keys.add(key)
        doc = response.decode("utf-8") if isinstance(response, bytes) else response
        chapters = sorted(
            extract_chapters(extract_script(doc), key=key),
            key=lambda chapter: chapter.start_time,
        )
        if not chapters:
            continue
        chapters_by_key[key] = chapters
        write_json(
            chapters_dir / f"{key}.json",
            {
                "version": CHAPTERS_VERSION,
                "chapters": [
                    {"startTime": chapter.start_time, "title": chapter.title}
                    for chapter in chapters
                ],
            },
        )
    return chapters_by_key, transcript_keys


def render_podcast(paths: Paths) -> None:
    info: dict[str, dict[str, str]] = read_json(paths.transcript_info_file)
    audio: dict[str, str] = read_json(paths.podcast_url_file)
    current_date = datetime.datetime.now(TZ).date().strftime("%a, %d %b %Y")

    chapters_by_key, transcript_keys = _episode_chapters(
        paths, info, _load_documents(paths)
    )

    items = []
    for key, info_item in info.items():
        title = info_item["name"][12:]
        date = pd.to_datetime(f"20{key[:6]}", format="%Y%m%d")
        pub_date = date.strftime("%a, %d %b %Y")
        chapters_url = (
            f"{SITE_URL}/podcast/chapters/{key}.json"
            if key in chapters_by_key
            else None
        )
        transcript_url = (
            f"{SITE_URL}/html/{key}.html" if key in transcript_keys else None
        )
        items.append(
            (title, pub_date, key, audio[key], chapters_url, transcript_url)
        )

    template = Template(
        filename=str(paths.templates / "podcast_index.html")
    )
    xml = template.render(current_date=current_date, item_li=items)
    out_file = paths.podcast_dir / "podcast.xml"
    write_text(out_file, xml)
    LOGGER.info("%s saved", out_file)
