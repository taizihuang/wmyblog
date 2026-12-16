"""HTTP helpers.

The main site uses blocking requests, while the bulk downloaders (Google Docs,
guestbook pages, Guancha pages) share a small resumable async downloader.
"""

from __future__ import annotations

import asyncio
import logging
import platform
from pathlib import Path
from typing import Any

import aiohttp
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .storage import read_pickle, write_pickle

LOGGER = logging.getLogger(__name__)

DOWNLOAD_COLUMNS = ["url", "response", "status"]


class HttpError(RuntimeError):
    def __init__(self, url: str, status: int, message: str = "") -> None:
        super().__init__(f"[{status}] {url} {message}".strip())
        self.url = url
        self.status = status


def create_session(
    headers: dict[str, str] | None = None,
    *,
    proxy: str | None = None,
    retries: int = 2,
) -> requests.Session:
    """Return a session with connection reuse and retries for transient errors."""

    session = requests.Session()
    if headers:
        session.headers.update(headers)
    if proxy:
        session.proxies.update({"http": proxy, "https": proxy})

    retry = Retry(
        total=retries,
        backoff_factor=0.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def get(session: requests.Session, url: str, *, timeout: float = 30) -> requests.Response:
    response = session.get(url, timeout=timeout)
    if response.status_code != 200:
        raise HttpError(url, response.status_code, response.text[:200])
    return response


class Downloader:
    """Download a list of URLs into a persisted ``url/response/status`` frame.

    Successful responses are never overwritten by a failed retry.  The frame is
    written after every batch so an interrupted run can be resumed by running
    the same command again.
    """

    ERROR_RESPONSE = b"NULL from response"
    ERROR_STATUS = 400

    def __init__(
        self,
        urls: list[str],
        out_file: Path,
        *,
        headers: dict[str, str] | None = None,
        proxy: str | None = None,
        delay: float = 1.0,
        retries: int = 3,
        timeout: float = 60,
        override: bool = False,
        batch_size: int = 200,
    ) -> None:
        # Keep the caller's order while removing duplicates.
        self.urls = list(dict.fromkeys(urls))
        self.out_file = Path(out_file)
        self.headers = headers
        self.proxy = proxy or None
        self.delay = delay
        self.retries = max(1, retries)
        self.timeout = timeout
        self.override = override
        self.batch_size = max(1, batch_size)

        if self.out_file.exists():
            self.df = read_pickle(self.out_file)
        else:
            self.df = pd.DataFrame(columns=DOWNLOAD_COLUMNS)

    # -- urls -------------------------------------------------------------

    def _targets(self) -> list[str]:
        if self.override or self.df.empty:
            return list(self.urls)
        done = set(self.df.loc[self.df["status"] == 200, "url"])
        return [url for url in self.urls if url not in done]

    # -- async fetching ---------------------------------------------------

    def _run_async(self, urls: list[str], concurrency: int) -> list[dict[str, Any]]:
        if platform.system() == "Windows":
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        return asyncio.run(self._fetch_all(urls, concurrency))

    async def _fetch_all(
        self, urls: list[str], concurrency: int
    ) -> list[dict[str, Any]]:
        semaphore = asyncio.Semaphore(max(1, concurrency))
        timeout = aiohttp.ClientTimeout(total=self.timeout)

        async with aiohttp.ClientSession(
            headers=self.headers, timeout=timeout
        ) as session:
            async def fetch(url: str) -> dict[str, Any]:
                status = self.ERROR_STATUS
                body = self.ERROR_RESPONSE
                try:
                    async with semaphore:
                        async with session.get(url, proxy=self.proxy) as response:
                            status = response.status
                            body = await response.read()
                except Exception as exc:  # network errors, timeouts, bad TLS...
                    LOGGER.warning("failed to download %s: %s", url, exc)
                if self.delay:
                    await asyncio.sleep(self.delay)
                return {"url": url, "response": body, "status": status}

            return await asyncio.gather(*(fetch(url) for url in urls))

    # -- main loop --------------------------------------------------------

    def _merge(self, new_rows: list[dict[str, Any]]) -> None:
        new = pd.DataFrame(new_rows, columns=DOWNLOAD_COLUMNS)
        if new.empty:
            return

        # Do not replace a previously successful response with a failed retry.
        if not self.df.empty:
            previous_ok = set(self.df.loc[self.df["status"] == 200, "url"])
            failed_old = new["url"].isin(previous_ok) & (new["status"] != 200)
            new = new.loc[~failed_old]

        self.df = pd.concat([self.df, new], ignore_index=True)
        self.df = self.df.drop_duplicates(subset="url", keep="last").reset_index(
            drop=True
        )
        write_pickle(self.df, self.out_file)

    def run(self, concurrency: int = 10) -> pd.DataFrame:
        remaining = self._targets()
        if not remaining:
            LOGGER.info("no urls to download for %s", self.out_file)
            return self.df

        LOGGER.info(
            "%s urls to download for %s", len(remaining), self.out_file
        )
        for attempt in range(self.retries):
            failed: list[str] = []
            for start in range(0, len(remaining), self.batch_size):
                batch = remaining[start : start + self.batch_size]
                rows = self._run_async(batch, concurrency)
                failed.extend(row["url"] for row in rows if row["status"] != 200)
                self._merge(rows)
            remaining = failed
            if not remaining:
                break
            LOGGER.warning(
                "%s urls still failing after attempt %s", len(remaining), attempt + 1
            )

        return self.df
