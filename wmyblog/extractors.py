"""Parsers that turn the upstream HTML/JSON payloads into records."""

from __future__ import annotations

import datetime
import hashlib
import re
from typing import Any

import pandas as pd

from .config import TZ

COMMENT_SOURCE_COLUMNS = [
    "comment",
    "reply",
    "nickname",
    "comment_date",
    "first_reply_date",
    "latest_reply_date",
    "id",
    "md5",
    "deleted",
]


def comment2md(comment: str) -> str:
    """Stable id for a UDN comment, independent of line-break markup."""

    normalized = comment.replace("\r\n", "").replace("\n", "").replace("<br>", "")
    return hashlib.md5(normalized.encode()).hexdigest()


def extract_article(doc: Any, art_id: str) -> dict[str, Any]:
    """Extract one article from a saved UDN page."""

    reply_list = doc.find(class_="REPLY_LI")
    if reply_list:
        reply_list.decompose()

    topic = doc.find(class_="article_topic")
    if topic is None:
        raise ValueError(f"article {art_id}: missing title element")
    title = topic.text

    date_element = doc.find(class_="DATE")
    if date_element:
        art_date = date_element.text.replace("发表日期 : ", "").replace("-", "/")
        date_element.decompose()
    else:
        date_element = doc.find(class_="article_datatime")
        if date_element is None:
            raise ValueError(f"article {art_id}: missing date element")
        art_date = date_element.text
    art_date = pd.to_datetime(art_date, format="%Y/%m/%d %H:%M")

    post = doc.find(id="article_show_content")
    if post is None:
        raise ValueError(f"article {art_id}: missing article body")

    # Point internal mirror links at the locally generated pages.
    for link in post.find_all("a", {"href": re.compile("MengyuanWang")}):
        link.attrs["href"] = link.attrs["href"].split("/")[-1] + ".html"
    for link in post.find_all("a", {"href": re.compile("wmyblog")}):
        link.attrs["href"] = link.attrs["href"].split("/")[-1]

    return {
        "id": art_id,
        "title": title,
        "art_date": art_date,
        "post": str(post),
    }


def _empty_comment(art_id: str) -> dict[str, Any]:
    return {
        "comment": "",
        "reply": "",
        "nickname": "",
        "comment_date": pd.NaT,
        "first_reply_date": pd.NaT,
        "latest_reply_date": pd.NaT,
        "id": art_id,
        "md5": "",
        "deleted": False,
    }


def _comment_from_block(block: Any, art_id: str) -> dict[str, Any]:
    comment = block(class_="rp5")[0].text.replace("\xa0", "")
    nickname = block(class_="rp2")[0].text
    comment_date = block(class_="rp4")[0].text

    reply = ""
    first_reply_date = ""
    if block(class_="rp"):
        first_reply_date = (
            block(class_="prt")[-1].text.replace("王孟源 於 ", "")
            .replace("回覆", "")
            .strip()
        )
        for element in block(class_="prt"):
            element.decompose()
        for reply_element in block.find_all(class_="rp"):
            reply += reply_element.text.replace("\r\n", "<br>")

    return {
        "comment": comment,
        "reply": reply,
        "nickname": nickname,
        "comment_date": comment_date,
        "first_reply_date": first_reply_date,
        "latest_reply_date": first_reply_date,
        "id": art_id,
        "md5": comment2md(comment),
        "deleted": False,
    }


def _normalize_comment_dates(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for record in records:
        record["comment_date"] = pd.to_datetime(
            record["comment_date"], format="%Y/%m/%d %H:%M"
        )
        record["first_reply_date"] = pd.to_datetime(
            record["first_reply_date"], format="%Y/%m/%d %H:%M"
        )
        record["latest_reply_date"] = record["first_reply_date"]
    return records


def extract_comments(doc: Any, art_id: str) -> list[dict[str, Any]]:
    """Extract the comment tree of one UDN article."""

    if doc.find(id="response_head"):
        records = [
            _comment_from_block(block, art_id)
            for block in doc.find_all(id=re.compile(r"rep\d+"))
        ]
    else:
        records = [_empty_comment(art_id)]
    return _normalize_comment_dates(records)


def extract_guestbook_comments(doc: Any) -> list[dict[str, Any]]:
    """Extract one page of the UDN guestbook."""

    blocks = doc.find_all("dt")
    if blocks:
        records = [_comment_from_block(block, "guestbook") for block in blocks]
    else:
        records = [_empty_comment("guestbook")]
    return _normalize_comment_dates(records)


def format_guancha_date(
    date_str: str, now: datetime.datetime | None = None
) -> str:
    """Normalize Guancha's absolute and relative timestamps."""

    if now is None:
        now = datetime.datetime.now(TZ)
    if now.tzinfo is not None:
        now = now.astimezone(TZ).replace(tzinfo=None)

    if "小时" in date_str:
        hours = int(date_str.split("小时")[0])
        return (now - datetime.timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M")
    if "昨天" in date_str:
        yesterday = (now.date() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        return date_str.replace("昨天", yesterday)
    if "分钟" in date_str:
        minutes = int(date_str.split("分钟")[0])
        return (now - datetime.timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M")
    if len(date_str) == 11:
        candidate = datetime.datetime.strptime(
            f"{now.year}-{date_str}", "%Y-%m-%d %H:%M"
        )
        # A month/day without a year can belong to the previous year around
        # New Year's Day.
        if candidate > now + datetime.timedelta(days=1):
            candidate = candidate.replace(year=now.year - 1)
        return candidate.strftime("%Y-%m-%d %H:%M")
    return date_str


def extract_guancha_comments(comment_dict: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract one page of Guancha user comments."""

    records: list[dict[str, Any]] = []
    for comment in comment_dict["data"]["comments"]:
        reply = comment["content"]
        first_reply_date = format_guancha_date(comment["created_at"])
        art_id = "guancha"
        art_url = comment["post_url"]
        if comment["title"] == "":
            title = "此文章已被删除"
        else:
            title = f"<a href={art_url}>{comment['title']}</a>"

        md5 = first_reply_date.replace(" ", "")
        if "parent_comment" in comment:
            parent = comment["parent_comment"]
            comment_text = parent["content"]
            nickname = f"{title} | {parent['user_nick']}"
            comment_date = format_guancha_date(parent["created_at"])
        else:
            comment_text = "留言"
            nickname = f"{title} | 留言"
            comment_date = first_reply_date

        records.append(
            {
                "comment": comment_text,
                "reply": reply,
                "nickname": nickname,
                "comment_date": pd.to_datetime(comment_date),
                "first_reply_date": pd.to_datetime(first_reply_date),
                "latest_reply_date": pd.to_datetime(first_reply_date),
                "id": art_id,
                "url": art_url,
                "md5": md5,
                "deleted": False,
                "tag": "",
            }
        )
    return records
