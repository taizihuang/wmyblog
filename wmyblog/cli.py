"""Command line interface for the mirror site.

Running without a subcommand keeps the historical behaviour:
``python main.py`` updates UDN comments/pages, then renders the blog.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from .config import UNREPLIED_SINCE, Paths
from .guestbook import download_guestbook
from .guancha import download_guancha
from .podcast import render_podcast
from .server import serve
from .site import SiteBuilder
from .transcripts import TranscriptRenderer, download_transcripts
from .udn import download_articles, download_comments

LOGGER = logging.getLogger(__name__)
DEFAULT_ROOT = Path(__file__).resolve().parents[1]
OK = 0
ERROR = 1


def configure_logging(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y/%m/%d %I:%M:%S",
    )


def render_blog(paths: Paths, builder: SiteBuilder | None = None) -> None:
    builder = builder or SiteBuilder(paths)
    builder.render_article_pages()
    builder.render_index_page()
    builder.render_guancha_page()


def render_all(paths: Paths) -> None:
    builder = SiteBuilder(paths)
    render_blog(paths, builder)
    builder.render_guestbook_page()
    TranscriptRenderer(paths).render_all()
    render_podcast(paths)


def update_blog(paths: Paths, proxy: str | None, unreplied_since: str) -> None:
    """The original ``python main.py`` workflow."""

    download_comments(paths, unreplied_since=unreplied_since, proxy=proxy)
    download_articles(paths, proxy=proxy)
    render_blog(paths)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python main.py",
        description="Maintain the Wang Meng-yuan blog mirror.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="repository root containing data/, html/ and search/ (default: this checkout)",
    )
    parser.add_argument("--proxy", help="optional proxy URL for all downloads")
    parser.add_argument("--verbose", action="store_true", help="enable debug logging")

    commands = parser.add_subparsers(dest="command")

    commands.add_parser(
        "update",
        help="download UDN comments/pages and render the blog (default)",
    )
    commands.add_parser("render", help="regenerate every page from local data")
    local_server = commands.add_parser(
        "serve",
        help="serve the site and tag-editing API (replaces python -m http.server)",
    )
    local_server.add_argument(
        "--host",
        default="127.0.0.1",
        help="address to bind (default: 127.0.0.1)",
    )
    local_server.add_argument(
        "--port",
        type=int,
        default=8000,
        help="port to listen on (default: 8000)",
    )

    comments = commands.add_parser(
        "fetch-comments", help="download new UDN comments"
    )
    comments.add_argument(
        "--unreplied-since",
        default=UNREPLIED_SINCE,
        help="also re-check unanswered comments newer than this date",
    )
    commands.add_parser(
        "fetch-articles", help="apply saved page snapshots to article.pkl"
    )
    commands.add_parser(
        "fetch-guancha", help="download Guancha comment threads"
    )
    commands.add_parser("fetch-guestbook", help="download UDN guestbook pages")

    transcripts = commands.add_parser(
        "fetch-transcripts", help="download Google Docs interview transcripts"
    )
    latest_group = transcripts.add_mutually_exclusive_group()
    latest_group.add_argument(
        "--latest",
        type=int,
        default=10,
        metavar="N",
        help="download only the newest N documents (default: 10)",
    )
    latest_group.add_argument(
        "--all",
        action="store_true",
        help="download every document",
    )

    commands.add_parser(
        "all",
        help="update every remote source, then regenerate every page",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    configure_logging(args.verbose)
    paths = Paths(args.root)
    paths.ensure_output_dirs()

    command = args.command or "update"
    try:
        if command == "update":
            update_blog(paths, args.proxy, UNREPLIED_SINCE)
        elif command == "render":
            render_all(paths)
        elif command == "serve":
            serve(paths, host=args.host, port=args.port)
        elif command == "fetch-comments":
            download_comments(
                paths,
                unreplied_since=args.unreplied_since,
                proxy=args.proxy,
            )
        elif command == "fetch-articles":
            download_articles(paths, proxy=args.proxy)
        elif command == "fetch-guancha":
            download_guancha(paths, proxy=args.proxy)
        elif command == "fetch-guestbook":
            download_guestbook(paths, proxy=args.proxy)
        elif command == "fetch-transcripts":
            download_transcripts(
                paths,
                latest_num=0 if args.all else args.latest,
                proxy=args.proxy,
            )
        elif command == "all":
            download_comments(paths, proxy=args.proxy)
            download_articles(paths, proxy=args.proxy)
            download_guancha(paths, proxy=args.proxy)
            download_guestbook(paths, proxy=args.proxy)
            download_transcripts(paths, proxy=args.proxy)
            render_all(paths)
        else:  # pragma: no cover - argparse guards this
            parser.error(f"unknown command: {command}")
    except Exception as exc:
        if args.verbose:
            LOGGER.exception("command %s failed", command)
        else:
            LOGGER.error("command %s failed: %s", command, exc)
        return ERROR
    return OK
