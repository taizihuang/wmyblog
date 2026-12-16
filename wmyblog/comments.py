"""Comment storage rules and template-ready formatting."""

from __future__ import annotations

import datetime
import re

import pandas as pd

from .config import COMMENT_START_DATE
from .extractors import comment2md
from .models import CommentRecord, NoteRecord, PostRecord

# A short spam wave in November 2023 is excluded from the mirror.
EXCLUDED_COMMENT_RANGE = (
    datetime.datetime(2023, 11, 24, 11, 0, 0),
    datetime.datetime(2023, 11, 25, 2, 0, 0),
)

COMMENT_AGGREGATIONS = {
    "comment": "last",
    "reply": "last",
    "nickname": "first",
    "first_reply_date": "min",
    "latest_reply_date": "max",
    "deleted": "first",
}

_BLOCK_HTML = re.compile(
    r"<(?:p|div|h[1-6]|ul|ol|li|blockquote|pre|table|figure|section|article)\b",
    re.IGNORECASE,
)
_FLOOR_PREFIX = re.compile(r"^\s*\d+[樓楼][.。．]\s*")


def strip_floor_prefix(nickname: str) -> str:
    """Remove the UDN floor prefix from a displayed nickname."""

    match = _FLOOR_PREFIX.match(nickname)
    if match is None:
        return nickname
    return nickname[match.end() :].strip() or nickname


def _is_block_html(text: str) -> bool:
    return _BLOCK_HTML.search(text) is not None


def _collapse_html_newlines(text: str) -> str:
    """Treat source newlines in block HTML as whitespace, not `<br>` breaks."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"\s*\n\s*", " ", text)


def _strip_redundant_paragraph_breaks(text: str) -> str:
    """Drop `<br>` runs that only duplicate the spacing of adjacent `<p>` blocks."""
    text = re.sub(
        r"(?:<br\s*/?>\s*)+(?=<p[\s>])", "", text, flags=re.IGNORECASE
    )
    return re.sub(
        r"(</p>)\s*(?:<br\s*/?>\s*)+$", r"\1", text, flags=re.IGNORECASE
    )


def extract_annotation_date(note: str) -> str:
    """Best-effort date for an annotation that has no entry in the date map."""

    index = note.find("【後註")
    window = note[index : index + 20]
    match = re.search(r"(\d{4}/\d{1,2}/\d{1,2})", window)
    if match:
        return pd.to_datetime(match[0], format="%Y/%m/%d").strftime("%Y-%m-%d")
    match = re.search(r"(\d{8})", window)
    if match:
        return pd.to_datetime(match[0], format="%Y%m%d").strftime("%Y-%m-%d")
    return "2000-01-01"


def merge_comment_tag(df_comment: pd.DataFrame, df_tag: pd.DataFrame) -> pd.DataFrame:
    """Attach the latest tag to every comment and sort the comment table."""

    tags = df_tag.drop_duplicates("md5", keep="first")
    start, end = EXCLUDED_COMMENT_RANGE
    excluded = (df_comment["first_reply_date"] >= start) & (
        df_comment["first_reply_date"] <= end
    )
    comments = df_comment.loc[~excluded].copy()
    comments["md5"] = comments["comment"].apply(comment2md)
    merged = pd.merge(comments, tags, on="md5", how="left")
    merged = merged.sort_values(
        by=["comment_date", "nickname", "comment"]
    ).reset_index(drop=True)
    merged.loc[merged["tag"].isna(), "tag"] = "empty/"
    return merged


def update_comment_records(
    df_comment: pd.DataFrame,
    df_new: pd.DataFrame,
    art_ids: list[str],
    *,
    start_date: str = COMMENT_START_DATE,
) -> pd.DataFrame:
    """Merge a fresh download into the stored comments.

    Comments newer than the oldest freshly downloaded comment that disappeared
    from the site are flagged as deleted.  Rows older than the cutoff are frozen.
    """

    cutoff = pd.Timestamp(start_date)
    fresh = df_new.loc[df_new["comment_date"] > cutoff].copy()
    updated = df_comment.copy()

    for art_id in art_ids:
        old_for_article = updated.loc[
            (updated["id"] == art_id) & (updated["comment_date"] > cutoff)
        ]
        new_for_article = fresh.loc[fresh["id"] == art_id]
        if new_for_article.empty:
            if not old_for_article.empty:
                updated.loc[old_for_article.index, "deleted"] = True
            continue

        oldest_new = new_for_article["comment_date"].min()
        new_md5 = set(new_for_article["md5"])
        disappeared = old_for_article.loc[
            (old_for_article["comment_date"] >= oldest_new)
            & (~old_for_article["md5"].isin(new_md5))
        ]
        if not disappeared.empty:
            updated.loc[disappeared.index, "deleted"] = True

    combined = pd.concat([updated, fresh], ignore_index=True)
    combined = (
        combined.groupby(["md5", "comment_date", "id"])
        .aggregate(COMMENT_AGGREGATIONS)
        .reset_index()
    )
    combined = combined.sort_values(
        by=["comment_date", "nickname", "comment"]
    ).reset_index(drop=True)
    return combined


class CommentFormatter:
    """Turn data rows into the HTML-ready records consumed by the templates."""

    def __init__(
        self,
        df_article: pd.DataFrame,
        df_tag: pd.DataFrame,
        title_dict: dict[str, str],
        note_date_dict: dict[str, str],
    ) -> None:
        self.titles = title_dict
        self.note_dates = note_date_dict
        self.articles = df_article.drop_duplicates("id", keep="first").set_index("id")
        self.tags = (
            df_tag.drop_duplicates("md5", keep="first")
            .set_index("md5")["tag"]
            .to_dict()
        )

    def title_for(self, art_id: str) -> str:
        if art_id in self.titles:
            return self.titles[art_id]
        if art_id in self.articles.index:
            return self.articles.loc[art_id, "title"]
        raise KeyError(f"no title known for article {art_id}")

    def _tag_for(self, md5: str, default: str) -> str:
        tag = self.tags.get(md5)
        return default if pd.isna(tag) else str(tag)

    def post_and_notes(
        self,
        art_id: str,
        post_content: str,
        note_contents: list[str],
    ) -> tuple[PostRecord, list[NoteRecord]]:
        title = self.title_for(art_id)
        art_date = self.articles.loc[art_id, "art_date"]
        post_date = art_date.strftime("%Y-%m-%d %H:%M:%S")
        post_tag = self._tag_for(f"{art_id}_article", "empty/")
        post = PostRecord(
            id=art_id,
            title=title,
            content=post_content,
            date=post_date,
            md5=f"{art_id}_article",
            tag=post_tag,
        )

        notes: list[NoteRecord] = []
        for index, content in enumerate(note_contents, start=1):
            md5 = f"{art_id}_note{index}"
            if md5 in self.note_dates:
                note_date = self.note_dates[md5]
            else:
                note_date = extract_annotation_date(content)
            notes.append(
                NoteRecord(
                    id=art_id,
                    title=f"{title} | 后注{index}",
                    content=content,
                    date=note_date,
                    md5=md5,
                    # This leading slash is kept from the original data format.
                    tag=self._tag_for(md5, "/empty"),
                )
            )
        return post, notes

    def format_comments(self, df_comment: pd.DataFrame) -> list[CommentRecord]:
        records: list[CommentRecord] = []
        for row in df_comment.itertuples(index=False):
            comment = row.comment
            if pd.isna(comment) or comment == "":
                continue
            if row.deleted:
                comment = f"<strike>{comment}</strike>"
            if _is_block_html(comment):
                comment = _collapse_html_newlines(comment)
            else:
                comment = comment.replace("\r\n", "<br><br>")
                comment = comment.replace("\r", "")
                comment = comment.replace("\n", "<br><br>")
                comment = comment.replace("<br><br><br>", "<br>")
                comment = comment.replace("<br><br><br>", "<br>")
            comment = _strip_redundant_paragraph_breaks(comment)

            nickname = str(row.nickname).replace("\u3000", " ")
            nickname = strip_floor_prefix(nickname)
            nickname = f"{self.title_for(row.id)} | {nickname}"
            comment_date = row.comment_date.strftime("%Y-%m-%d %H:%M")

            reply = "" if pd.isna(row.reply) else str(row.reply)
            reply_date = "NaT"
            if reply != "":
                if _is_block_html(reply):
                    reply = _collapse_html_newlines(reply)
                else:
                    reply = reply.replace("\n", "<br>")
                    reply = re.sub("^<br>", "", reply)
                    reply = re.sub("<br>$", "", reply)
                    reply = reply.replace("<br>", "<br><br>")
                    reply = reply.replace("<br><br><br>", "<br>")
                reply = _strip_redundant_paragraph_breaks(reply)
                latest = row.latest_reply_date
                if str(latest) != "NaT":
                    reply_date = latest.strftime("%Y-%m-%d %H:%M")
                    if row.first_reply_date == latest:
                        reply += f'<br><div class="TIME">{reply_date} 回复</div>'
                    else:
                        reply += (
                            '<br><div class="TIME">'
                            f'<a href="https://github.com/taizihuang/wmyblog/'
                            f'commits/main/html/{row.id}.html" '
                            f'sytle="color:black;">{reply_date} 修改</a></div>'
                        )

            tag = "" if pd.isna(row.tag) else str(row.tag)
            tag = tag.replace("。", "/").replace("、", "/")
            records.append(
                CommentRecord(
                    id=row.id,
                    comment=comment,
                    reply=reply,
                    nickname=nickname,
                    date=comment_date,
                    reply_date=reply_date,
                    md5=row.md5,
                    tag=tag,
                    deleted=bool(row.deleted),
                )
            )
        return records
