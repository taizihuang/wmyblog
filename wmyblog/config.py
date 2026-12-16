"""Project paths, remote endpoints and request headers."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Shanghai")

# ---------------------------------------------------------------------------
# Remote sources
# ---------------------------------------------------------------------------

UDN_UID = "MengyuanWang"
UDN_COMMENT_LIST_URL = (
    "https://blog.udn.com/blog/inc_2011/psn_article_ajax.jsp"
    f"?uid={UDN_UID}&f_FUN_CODE=new_rep"
)
UDN_COMMENT_URL = (
    "https://blog.udn.com/blog/article/article_reply_ajax.jsp"
    f"?uid={UDN_UID}&f_ART_ID={{art_id}}&pno=0"
)
GUESTBOOK_URL = (
    "https://blog.udn.com/v1/blog/guestbook/gblist_ajax.jsp"
    f"?uid={UDN_UID}&pno={{page}}"
)
GUANCHA_UID = "220525"
GUANCHA_COMMENTS_URL = (
    "https://user.guancha.cn/user/get-user-comments-v3"
    f"?page_no={{page}}&uid={GUANCHA_UID}&isSelf=0"
)
TRANSCRIPT_DOCUMENT_URL = "https://docs.google.com/document/d/{doc_id}/edit"

# Comments older than this instant are frozen in the local database.
COMMENT_START_DATE = "2018-01-01"
# Unanswered comments newer than this are re-checked on every UDN run.
UNREPLIED_SINCE = "2026-09-01"
# The mirror has a persistent cookie for UDN; allow overriding it from the
# environment when it expires.
UDN_COOKIE = os.environ.get("UDN_COOKIE", "_td=9505f9ed-d13b-4495-b48e-0b09e6caa60a")

GUESTBOOK_PAGES = tuple(range(86, 126))
GUANCHA_PAGES = tuple(range(1, 5))

# ---------------------------------------------------------------------------
# Headers
# ---------------------------------------------------------------------------


def browser_headers(
    *,
    user_agent: str,
    sec_ch_ua: str,
    cookie: str | None = None,
    referer: str | None = None,
) -> dict[str, str]:
    """Build the shared browser-like header set used by the scrapers."""

    headers = {
        "pragma": "no-cache",
        "cache-control": "no-cache",
        "sec-ch-ua": sec_ch_ua,
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "dnt": "1",
        "upgrade-insecure-requests": "1",
        "user-agent": user_agent,
        "accept": (
            "text/html,application/xhtml+xml,application/xml;q=0.9,"
            "image/avif,image/webp,image/apng,*/*;q=0.8,"
            "application/signed-exchange;v=b3;q=0.7"
        ),
        "sec-fetch-mode": "navigate",
        "sec-fetch-user": "?1",
        "sec-fetch-dest": "document",
        "accept-encoding": "gzip, deflate, br, zstd",
        "accept-language": (
            "en-US,en;q=0.9,zh-CN;q=0.8,zh-TW;q=0.7,zh;q=0.6,en-CA;q=0.5"
        ),
        "priority": "u=0, i",
    }
    if cookie:
        headers["cookie"] = cookie
    if referer:
        headers["referer"] = referer
        headers["sec-fetch-site"] = "same-origin"
    return headers


UDN_HEADERS = browser_headers(
    user_agent=(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36 Edg/152.0.0.0"
    ),
    sec_ch_ua='"Chromium";v="152", "Microsoft Edge";v="152", "Not_A Brand";v="24"',
    cookie=UDN_COOKIE,
    referer="https://blog.udn.com/MengyuanWang/article",
)

GUESTBOOK_HEADERS = browser_headers(
    user_agent=(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0"
    ),
    sec_ch_ua='"Chromium";v="142", "Microsoft Edge";v="142", "Not_A Brand";v="99"',
    cookie=UDN_COOKIE,
    referer="https://blog.udn.com/MengyuanWang/article",
)

GUANCHA_HEADERS = browser_headers(
    user_agent=(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0"
    ),
    sec_ch_ua='"Chromium";v="142", "Microsoft Edge";v="142", "Not_A Brand";v="99"',
    referer="https://blog.udn.com/MengyuanWang/article",
)


# ---------------------------------------------------------------------------
# Local paths
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Paths:
    """All files read or written by the project."""

    root: Path = field(default_factory=lambda: Path.cwd())
    templates: Path = field(
        default_factory=lambda: Path(__file__).resolve().parent / "templates"
    )

    def __post_init__(self) -> None:
        object.__setattr__(self, "root", Path(self.root).resolve())
        object.__setattr__(self, "templates", Path(self.templates).resolve())

    @property
    def data_dir(self) -> Path:
        return self.root / "data"

    @property
    def html_dir(self) -> Path:
        return self.root / "html"

    @property
    def page_dir(self) -> Path:
        return self.root / "page"

    @property
    def search_dir(self) -> Path:
        return self.root / "search"

    @property
    def podcast_dir(self) -> Path:
        return self.root / "podcast"

    @property
    def index_file(self) -> Path:
        return self.root / "index.html"

    @property
    def rss_file(self) -> Path:
        return self.root / "rss.xml"

    @property
    def article_file(self) -> Path:
        return self.data_dir / "article.pkl"

    @property
    def comment_file(self) -> Path:
        return self.data_dir / "comment.pkl"

    @property
    def tag_file(self) -> Path:
        return self.data_dir / "tag.pkl"

    @property
    def guest_raw_file(self) -> Path:
        return self.data_dir / "guestbook.pkl"

    @property
    def guest_file(self) -> Path:
        return self.data_dir / "guest.pkl"

    @property
    def guancha_raw_file(self) -> Path:
        return self.data_dir / "guancha.pkl"

    @property
    def guancha_file(self) -> Path:
        return self.data_dir / "guan.pkl"

    @property
    def transcript_file(self) -> Path:
        return self.data_dir / "transcript_data.pkl"

    @property
    def transcript_info_file(self) -> Path:
        return self.data_dir / "transcript_info.json"

    @property
    def podcast_url_file(self) -> Path:
        return self.data_dir / "podcast_url.json"

    @property
    def annotation_date_file(self) -> Path:
        return self.data_dir / "annotation_date.json"

    @property
    def title_file(self) -> Path:
        return self.data_dir / "title_dict.json"

    @property
    def id_file(self) -> Path:
        return self.data_dir / "id_dict.json"

    @property
    def correction_file(self) -> Path:
        return self.data_dir / "correction.json"

    @property
    def ct_dir(self) -> Path:
        return self.data_dir / "ct_article"

    def ensure_output_dirs(self) -> None:
        for directory in (self.html_dir, self.search_dir, self.podcast_dir):
            directory.mkdir(parents=True, exist_ok=True)
