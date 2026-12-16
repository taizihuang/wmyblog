"""Records passed from extraction/formatting code to the templates."""

from __future__ import annotations

from typing import NamedTuple


class PostRecord(NamedTuple):
    id: str
    title: str
    content: str
    date: str
    md5: str
    tag: str


class NoteRecord(NamedTuple):
    id: str
    title: str
    content: str
    date: str
    md5: str
    tag: str


class CommentRecord(NamedTuple):
    id: str
    comment: str
    reply: str
    nickname: str
    date: str
    reply_date: str
    md5: str
    tag: str
    deleted: bool


POST_COLUMNS = list(PostRecord._fields)
NOTE_COLUMNS = list(NoteRecord._fields)
COMMENT_COLUMNS = list(CommentRecord._fields)
