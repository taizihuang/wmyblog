"""Download and render the interview transcripts."""

from __future__ import annotations

import html as _html
import json
import logging
import re
from dataclasses import dataclass
from typing import Any

import pandas as pd
from bs4 import BeautifulSoup
from mako.template import Template

from .config import (
    TRANSCRIPT_DOCUMENT_URL,
    Paths,
)
from .http import Downloader
from .storage import read_json, read_pickle, write_json, write_text
from .tags import render_tag_control

LOGGER = logging.getLogger(__name__)


# -- download -------------------------------------------------------------


def select_latest_keys(info: dict[str, Any], latest_num: int) -> list[str]:
    keys = list(info)
    if latest_num <= 0:
        return keys
    return keys[-latest_num:]


def download_transcripts(
    paths: Paths,
    *,
    latest_num: int = 10,
    proxy: str | None = None,
) -> None:
    """Download the newest Google Docs transcripts (0 means all)."""

    info = read_json(paths.transcript_info_file)
    keys = select_latest_keys(info, latest_num)
    urls = [
        TRANSCRIPT_DOCUMENT_URL.format(doc_id=info[key]["id"]) for key in keys
    ]
    LOGGER.info("downloading %s transcript documents", len(urls))
    Downloader(
        urls,
        paths.transcript_file,
        proxy=proxy,
        delay=1,
        override=True,
    ).run(concurrency=2)


# -- extraction -----------------------------------------------------------


def extract_script(doc: str) -> str:
    """Extract the text commands embedded in a Google Docs HTML response.

    Each ``commands`` array can contain commands without a text payload.  The
    first command carrying an ``s`` field in every array is appended, matching
    the order used by the document.
    """

    decoder = json.JSONDecoder()
    parts: list[str] = []
    for match in re.finditer(r'"commands":\[', doc):
        start = match.end() - 1
        try:
            commands, _ = decoder.raw_decode(doc[start:])
        except json.JSONDecodeError:
            LOGGER.warning("could not decode a transcript command block")
            continue
        for command in commands:
            if isinstance(command, dict) and "s" in command:
                parts.append(command["s"])
                break
    return "".join(parts)


def add_timestamps(content: str) -> str:
    """Turn ``Speaker mm:ss`` lines into clickable seek links."""

    timestamp_list = re.findall(r"<br>(.{3,10}\d{2}:\d{2}) {0,2}<br>", content)
    for timestamp in timestamp_list:
        timestamp = timestamp.replace("<br>", "")
        author = timestamp.split(" ")[0]
        time_text = timestamp.split(" ")[-1]
        hms = time_text.split(":")
        if len(hms) == 3:
            seconds = 3600 * int(hms[0]) + 60 * int(hms[1]) + int(hms[2])
        else:
            seconds = 60 * int(hms[0]) + int(hms[1])
        content = content.replace(
            timestamp, f'<a onclick="seek({seconds})">{author} {time_text}</a>'
        )
    return content


@dataclass(frozen=True)
class Chapter:
    """A transcript chapter and its position in the episode audio."""

    title: str
    start_time: int


# A timestamp line consists of a speaker name and an ``mm:ss`` (or ``hh:mm:ss``)
# value.  Match the whole line so prose containing a clock-like value is not
# mistaken for the start of a chapter.
_CHAPTER_TIMESTAMP_RE = re.compile(
    r"^\s*[^<>]{1,20}?\s+(\d{1,2}:\d{2}(?::\d{2})?)\s*$"
)


def timestamp_to_seconds(value: str) -> int:
    """Convert an ``mm:ss`` or ``hh:mm:ss`` timestamp to seconds."""

    parts = [int(part) for part in value.split(":")]
    if len(parts) == 3:
        return 3600 * parts[0] + 60 * parts[1] + parts[2]
    if len(parts) == 2:
        return 60 * parts[0] + parts[1]
    raise ValueError(f"invalid timestamp: {value!r}")


def extract_chapters(content: str, *, key: str = "") -> list[Chapter]:
    """Extract chapters and their starting timestamps from a transcript.

    Each ``<h2>`` heading opens a chapter, and the first speaker timestamp in
    that section is its start time.  Chapters without a timestamp are skipped
    and reported so the transcript can be corrected.
    """

    chapters: list[Chapter] = []
    sections = re.split(r"<h2>(.*?)</h2>", content, flags=re.DOTALL)
    for index in range(1, len(sections), 2):
        title = _html.unescape(re.sub(r"<[^>]+>", "", sections[index])).strip()
        body = sections[index + 1] if index + 1 < len(sections) else ""
        lines = re.split(r"<br\s*/?>|\r?\n", body)
        match = next(
            (match for match in map(_CHAPTER_TIMESTAMP_RE.match, lines) if match),
            None,
        )
        if match is None:
            LOGGER.warning(
                "missing timestamp for chapter %r in transcript %s; "
                "skipping chapter",
                title,
                key or "<unknown>",
            )
            continue
        chapters.append(
            Chapter(
                title=title,
                start_time=timestamp_to_seconds(match.group(1)),
            )
        )
    return chapters


def _script_tag_map(df_tag: pd.DataFrame) -> dict[str, str]:
    script_tags = df_tag.loc[
        df_tag["md5"].str.contains(r"\[", regex=True, na=False)
    ].copy()
    script_tags = script_tags.drop_duplicates("md5", keep="first")
    return script_tags.set_index("md5")["tag"].to_dict()


# -- rendering ------------------------------------------------------------


class TranscriptRenderer:
    def __init__(self, paths: Paths) -> None:
        self.paths = paths
        self.info: dict[str, Any] = read_json(paths.transcript_info_file)
        self.audio: dict[str, str] = read_json(paths.podcast_url_file)
        self.tags = _script_tag_map(read_pickle(paths.tag_file))
        self.docs = self._load_documents()
        self.page_template = Template(
            filename=str(paths.templates / "transcript_page.html")
        )
        self.index_template = Template(
            filename=str(paths.templates / "transcript_index.html")
        )

    def _load_documents(self) -> dict[str, bytes]:
        frame = read_pickle(self.paths.transcript_file)
        documents: dict[str, bytes] = {}
        for row in frame.itertuples(index=False):
            documents.setdefault(row.url, row.response)
        return documents

    def _document_text(self, key: str) -> tuple[str, str]:
        doc_id = self.info[key]["id"]
        url = TRANSCRIPT_DOCUMENT_URL.format(doc_id=doc_id)
        response = self.docs.get(url)
        if response is None:
            raise KeyError(f"transcript document for {key} is missing: {url}")
        if isinstance(response, str):
            return url, response
        return url, response.decode("utf-8")

    def save_script(
        self,
        name: str,
        url: str,
        doc: str,
        audio_url: str,
    ) -> list[str]:
        """Render one transcript page and return its chapter titles."""

        title = name[12:]
        art_date = f"20{name[:2]}-{name[2:4]}-{name[4:6]}"
        text = extract_script(doc)
        content = text.replace("\n", "<br>")
        body = add_timestamps(content)
        html = self.page_template.render(
            title=title,
            url=url,
            audio_url=audio_url,
            date=art_date,
            body=body,
        )

        soup = BeautifulSoup(html, features="lxml")
        chapter_titles: list[str] = []
        replacements: dict[str, str] = {}
        token_prefix = "@@WMYBLOG_CHAPTER_"
        tag_prefix = "@@WMYBLOG_TAG_"
        for index, heading in enumerate(soup.find_all("h2")):
            heading_title = heading.text
            chapter_titles.append(heading_title)
            heading_id = f"{name[:12]}_{heading_title}".replace(" ", "")
            heading_tag = self.tags.get(heading_id, "empty/")

            chapter_token = f"{token_prefix}{index}@@"
            tag_token = f"{tag_prefix}{index}@@"
            heading.string = chapter_token
            heading.insert_after(tag_token)
            heading_title_attr = _html.escape(heading_title, quote=True)

            # The original page wrapped the heading in an extra <h2>; keep the
            # generated markup stable for the existing CSS and anchors.
            replacements[chapter_token] = (
                f'<h2 id="{heading_title_attr}" onclick="scrollPage(\'toc\')">'
                f'<a class="ANCHOR" href="#{heading_title_attr}" '
                'onclick="event.stopPropagation()" '
                'aria-label="复制章节链接" title="复制章节链接">#</a>'
                f"{heading_title}</h2>"
            )
            replacements[tag_token] = f"""
        <div class="LI">
        <div class="USER" id="{_html.escape(heading_id, quote=True)}">
        {render_tag_control(heading_tag, heading_id)}
        </div></div>
        """

        toc = "".join(
            f"""<div><a onclick="scrollPage('{chapter}')">{chapter}</a></div>"""
            for chapter in chapter_titles
        )
        toc_element = soup.find(id="toc")
        if toc_element is None:
            raise ValueError("transcript template has no #toc element")
        toc_element.string = "@@WMYBLOG_TOC@@"
        replacements["@@WMYBLOG_TOC@@"] = toc

        html_str = str(soup)
        for token, replacement in replacements.items():
            html_str = html_str.replace(token, replacement)
        html_str = html_str.replace("<br/><br/>", "<br/>\n<br/>")
        html_str = html_str.replace("</a><br/>", "</a>\n<br/>")

        out_file = self.paths.html_dir / f"{name[:12]}.html"
        write_text(out_file, html_str)
        LOGGER.info("%s saved", out_file)
        return chapter_titles

    def render_pages(self) -> None:
        art_li = []
        for key, info in self.info.items():
            url, doc = self._document_text(key)
            name = info["name"]
            audio_url = self.audio[key]
            chapters = self.save_script(name, url, doc, audio_url)
            art_date = f"20{key[:2]}-{key[2:4]}-{key[4:6]}"
            art_li.append((key, name[6:], art_date, chapters))

        write_text(
            self.paths.html_dir / "transcript.html",
            self.index_template.render(art_li=art_li[::-1]),
        )

    def render_search(self) -> None:
        records = []
        for key, info in self.info.items():
            _, doc = self._document_text(key)
            title = info["name"]
            content = extract_script(doc)
            art_date = f"20{key[:2]}-{key[2:4]}-{key[4:6]}"
            chapters = content.split("<h2>")
            anchor = "article_show_content"
            if len(chapters) > 1 and "</h2>" in chapters[1]:
                anchor = chapters[1].split("</h2>", 1)[0]
            for chapter in chapters:
                if "</h2>" in chapter:
                    title, content = chapter.split("</h2>", 1)
                    anchor = title
                else:
                    content = chapter
                script_uuid = f"{key}_{title}".replace(" ", "")
                script_tag = self.tags.get(script_uuid, "empty/")
                if title == "片花":
                    continue
                encoded_key = key.replace("[", "%5b").replace("]", "%5d")
                records.append(
                    {
                        "key": info["id"],
                        "id": encoded_key,
                        "title": title,
                        "date": art_date,
                        "content": content,
                        "md5": script_uuid,
                        "anchor": anchor,
                        "tag": script_tag,
                    }
                )
        write_json(
            self.paths.search_dir / "transcript.json",
            {"transcript": records},
        )
        LOGGER.info("transcript search data written")

    def render_all(self) -> None:
        self.render_pages()
        self.render_search()
