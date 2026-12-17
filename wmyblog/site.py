"""Render the blog pages, search data and feed from local data."""

from __future__ import annotations

import datetime
import json
import logging
import re

import pandas as pd
from mako.template import Template
from zhconv import convert

from .article_merger import ArticleMerger
from .comments import CommentFormatter, merge_comment_tag
from .config import TZ, Paths
from .models import (
    COMMENT_COLUMNS,
    NOTE_COLUMNS,
    POST_COLUMNS,
    CommentRecord,
    NoteRecord,
    PostRecord,
)
from .storage import read_json, read_pickle, write_json, write_text

LOGGER = logging.getLogger(__name__)
TITLE_TAG_PREFIX = re.compile(r"^(?:\s*【[^】]*】)+\s*")


def _strip_title_tags(title: str) -> str:
    stripped = TITLE_TAG_PREFIX.sub("", title).strip()
    return stripped or title


class SiteBuilder:
    def __init__(self, paths: Paths) -> None:
        self.paths = paths
        self.articles = read_pickle(paths.article_file)
        self.raw_comments = read_pickle(paths.comment_file)
        self.tags = read_pickle(paths.tag_file)
        self.guests = read_pickle(paths.guest_file)
        self.guancha = read_pickle(paths.guancha_file)
        self.titles: dict[str, str] = read_json(paths.title_file)
        self.note_dates: dict[str, str] = read_json(paths.annotation_date_file)

        self.merger = ArticleMerger(paths, self.articles)
        self.formatter = CommentFormatter(
            self.articles, self.tags, self.titles, self.note_dates
        )
        self.comments = merge_comment_tag(self.raw_comments, self.tags)

        self.post_list: list[PostRecord] = []
        self.note_list: list[NoteRecord] = []
        self.comment_list: list[CommentRecord] = []

        self.article_template = Template(
            filename=str(paths.templates / "wmyblog_page.html")
        )
        self.index_template = Template(
            filename=str(paths.templates / "wmyblog_index.html")
        )
        self.guancha_template = Template(
            filename=str(paths.templates / "guancha_page.html")
        )
        self.guestbook_template = Template(
            filename=str(paths.templates / "guestbook_page.html")
        )
        self.latest_template = Template(
            filename=str(paths.templates / "wmyblog_latest.html")
        )
        self.rss_template = Template(
            filename=str(paths.templates / "wmyblog_rss.html")
        )

    # -- individual pages -------------------------------------------------

    def _comments_by_article(self) -> dict[str, pd.DataFrame]:
        return {
            art_id: group
            for art_id, group in self.comments.groupby("id", sort=False)
        }

    def render_article_page(
        self,
        art_id: str,
        comments_by_article: dict[str, pd.DataFrame],
    ) -> tuple[list[PostRecord], list[NoteRecord], list[CommentRecord]]:
        post_content, note_contents = self.merger.split(art_id)
        post, notes = self.formatter.post_and_notes(
            art_id, post_content, note_contents
        )
        article_comments = comments_by_article.get(
            art_id, self.comments.iloc[0:0]
        )
        comments = self.formatter.format_comments(article_comments)

        html = self.article_template.render(
            post_data=[post],
            note_data=notes,
            comment_data=comments,
        )
        html = html.replace("\r\n", "\n").replace("\r", "")
        write_text(self.paths.html_dir / f"{art_id}.html", html)
        return [post], notes, comments

    # -- search data ------------------------------------------------------

    @staticmethod
    def _write_search_data(
        paths: Paths,
        posts: list[PostRecord],
        notes: list[NoteRecord],
        comments: list[CommentRecord],
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        df_post = pd.DataFrame(posts, columns=POST_COLUMNS)
        df_post = df_post.sort_values("date").reset_index(drop=True)

        df_note = pd.DataFrame(notes, columns=NOTE_COLUMNS)
        df_note = df_note.sort_values("date").reset_index(drop=True)

        df_comment = pd.DataFrame(comments, columns=COMMENT_COLUMNS)
        df_comment = df_comment.sort_values(["date", "md5"]).reset_index(drop=True)

        write_json(
            paths.search_dir / "article.json",
            {"article": df_post.to_dict("records")},
        )
        write_json(
            paths.search_dir / "annotation.json",
            {"annotation": df_note.to_dict("records")},
        )
        write_json(
            paths.search_dir / "comment.json",
            {"comment": df_comment.to_dict("records")},
        )
        return df_post, df_note, df_comment

    # -- latest comments / RSS -------------------------------------------

    def _latest_comment_records(
        self, df_note: pd.DataFrame, df_comment: pd.DataFrame
    ) -> list[CommentRecord]:
        note_recent = df_note.iloc[-30:].copy()
        note_recent = note_recent.rename(columns={"content": "reply"})
        note_recent["nickname"] = note_recent["title"].map(
            lambda value: value.split("| ")[-1]
        )
        note_recent["comment"] = note_recent["title"].map(
            lambda value: value.split("| ")[-1]
        )
        note_recent["comment_date"] = pd.to_datetime(
            note_recent["date"], format="%Y-%m-%d"
        )
        note_recent["comment_date"] = note_recent["comment_date"].map(
            lambda value: value + datetime.timedelta(days=1)
        )
        note_recent["reply_date"] = note_recent["comment_date"]
        note_recent["deleted"] = False

        comment_recent = df_comment.loc[df_comment["reply"] != ""].iloc[-60:].copy()
        comment_recent["comment_date"] = pd.to_datetime(
            comment_recent["date"], format="%Y-%m-%d %H:%M"
        )
        comment_recent["reply_date"] = pd.to_datetime(
            comment_recent["reply_date"], format="%Y-%m-%d %H:%M"
        )
        comment_recent["nickname"] = comment_recent["nickname"].map(
            lambda value: value.split("| ")[-1]
        )
        recent = pd.concat([comment_recent, note_recent], ignore_index=True)
        recent = recent.sort_values(
            "reply_date", ascending=False
        ).reset_index(drop=True)
        recent["first_reply_date"] = "NaT"
        recent["latest_reply_date"] = "NaT"
        recent["reply"] = recent["reply"].map(
            lambda value: value.replace("\r\n", "")
        )
        return self.formatter.format_comments(recent)[:60]

    def _render_latest_and_rss(
        self, df_note: pd.DataFrame, df_comment: pd.DataFrame
    ) -> None:
        comments = self._latest_comment_records(df_note, df_comment)
        refresh_date = datetime.datetime.now(TZ).strftime("%Y-%m-%dT%H:%M:%S")

        latest_html = self.latest_template.render(
            date=refresh_date, comment_data=comments
        )
        write_text(self.paths.html_dir / "new_comment.html", latest_html)

        rss = self.rss_template.render(date=refresh_date, comment_data=comments)
        rss = (
            rss.replace("&lt;br&gt;", "<br>")
            .replace("&lt;", "<")
            .replace("&gt;", ">")
        )
        write_text(self.paths.rss_file, rss)

    # -- public render entry points --------------------------------------

    def render_article_pages(self) -> None:
        self.post_list = []
        self.note_list = []
        self.comment_list = []
        self.comments = merge_comment_tag(self.raw_comments, self.tags)
        comments_by_article = self._comments_by_article()

        for art_id in self.articles["id"]:
            posts, notes, comments = self.render_article_page(
                art_id, comments_by_article
            )
            self.post_list.extend(posts)
            self.note_list.extend(notes)
            self.comment_list.extend(comments)

        df_post, df_note, df_comment = self._write_search_data(
            self.paths, self.post_list, self.note_list, self.comment_list
        )
        self._render_latest_and_rss(df_note, df_comment)
        LOGGER.info("rendered %s article pages", len(self.post_list))

    def _index_tags(self) -> dict[str, list[str]]:
        """Read each article's tags from the generated search data."""

        article_tags: dict[str, list[str]] = {}
        article_file = self.paths.search_dir / "article.json"
        if not article_file.exists():
            return article_tags

        for record in read_json(article_file).get("article", []):
            article_tags[str(record.get("id", ""))] = list(
                dict.fromkeys(
                    tag
                    for tag in str(record.get("tag", "")).split("/")
                    if tag
                )
            )
        return article_tags

    def render_index_page(self) -> None:
        art_li = []
        article_title_forms: dict[str, tuple[str, str]] = {}
        for row in self.articles.iloc[::-1].itertuples(index=False):
            title = _strip_title_tags(self.titles.get(row.id, row.title))
            art_date = str(row.art_date).split(" ")[0]
            art_li.append((row.id, title, art_date))
            article_title_forms[row.id] = (
                convert(title, "zh-tw"),
                convert(title, "zh-cn"),
            )
        article_tags = self._index_tags()
        article_tags_json = {
            art_id: json.dumps(tags, ensure_ascii=False)
            for art_id, tags in article_tags.items()
        }
        write_text(
            self.paths.index_file,
            self.index_template.render(
                art_li=art_li,
                article_tags=article_tags,
                article_tags_json=article_tags_json,
                article_title_forms=article_title_forms,
            ),
        )

    def render_guancha_page(self) -> None:
        comments = self.formatter.format_comments(self.guancha)
        write_text(
            self.paths.html_dir / "guancha.html",
            self.guancha_template.render(comment_data=comments),
        )

    def render_guestbook_page(self) -> None:
        comments = self.formatter.format_comments(
            self.guests.sort_values(
                "comment_date", ascending=False, kind="stable"
            )
        )
        write_text(
            self.paths.html_dir / "guestbook.html",
            self.guestbook_template.render(comment_data=comments),
        )
