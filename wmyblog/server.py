"""Local HTTP server for the site and its tag-editing API."""

from __future__ import annotations

import json
import logging
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import unquote, urlparse

from .config import Paths
from .tags import update_tag

LOGGER = logging.getLogger(__name__)

API_PATH = "/api/tag"
MAX_REQUEST_BODY = 64 * 1024
MAX_MD5_LENGTH = 512
MAX_TAG_LENGTH = 4096
STATIC_ROOT_FILES = {
    "",
    "/",
    "/index.html",
    "/rss.xml",
    "/CNAME",
    "/favicon.ico",
}
STATIC_ROOT_DIRS = {"html", "search", "podcast"}


class LocalSiteHandler(SimpleHTTPRequestHandler):
    def __init__(
        self,
        *args: Any,
        directory: str,
        paths: Paths,
        tag_lock: threading.Lock,
        **kwargs: Any,
    ) -> None:
        self.paths = paths
        self.tag_lock = tag_lock
        super().__init__(*args, directory=directory, **kwargs)

    def log_message(self, message_format: str, *args: Any) -> None:
        LOGGER.info("%s - %s", self.address_string(), message_format % args)

    def _static_allowed(self) -> bool:
        path = unquote(urlparse(self.path).path)
        if path in STATIC_ROOT_FILES:
            return True
        parts = [part for part in path.split("/") if part]
        if not parts or ".." in parts:
            return False
        return parts[0] in STATIC_ROOT_DIRS

    def send_head(self):
        if not self._static_allowed():
            self.send_error(404, "File not found")
            return None
        return super().send_head()

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _same_origin(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True
        host = self.headers.get("Host", "")
        return origin in {f"http://{host}", f"https://{host}"}

    def _read_tag_request(self) -> tuple[str, str] | None:
        content_type = (
            self.headers.get("Content-Type", "")
            .split(";", 1)[0]
            .strip()
            .lower()
        )
        if content_type != "application/json":
            self._send_json(
                415, {"error": "Content-Type must be application/json"}
            )
            return None

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"error": "invalid Content-Length"})
            return None
        if length <= 0:
            self._send_json(400, {"error": "empty request body"})
            return None
        if length > MAX_REQUEST_BODY:
            self._send_json(413, {"error": "request body is too large"})
            return None

        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "invalid JSON"})
            return None
        if not isinstance(payload, dict):
            self._send_json(400, {"error": "JSON object required"})
            return None

        md5 = payload.get("md5")
        tag = payload.get("tag")
        if not isinstance(md5, str) or not isinstance(tag, str):
            self._send_json(400, {"error": "md5 and tag must be strings"})
            return None
        md5 = md5.strip()
        tag = tag.strip()
        if not md5 or not tag:
            self._send_json(400, {"error": "md5 and tag are required"})
            return None
        if len(md5) > MAX_MD5_LENGTH or len(tag) > MAX_TAG_LENGTH:
            self._send_json(413, {"error": "md5 or tag is too long"})
            return None
        return md5, tag

    def _handle_tag_update(self) -> None:
        if urlparse(self.path).path != API_PATH:
            self.send_error(404)
            return
        if not self._same_origin():
            self._send_json(403, {"error": "cross-origin request rejected"})
            return

        request = self._read_tag_request()
        if request is None:
            return
        md5, tag = request
        try:
            with self.tag_lock:
                update_tag(self.paths, md5, tag)
        except Exception:
            LOGGER.exception("failed to save tag for %s", md5)
            self._send_json(500, {"error": "failed to save tag"})
            return
        LOGGER.info("saved tag for %s", md5)
        self._send_json(200, {"md5": md5, "tag": tag})

    def do_POST(self) -> None:
        self._handle_tag_update()

    def do_PUT(self) -> None:
        self._handle_tag_update()


class LocalHTTPServer(ThreadingHTTPServer):
    daemon_threads = True


def create_server(
    paths: Paths,
    host: str = "127.0.0.1",
    port: int = 8000,
) -> LocalHTTPServer:
    tag_lock = threading.Lock()
    handler = partial(
        LocalSiteHandler,
        directory=str(paths.root),
        paths=paths,
        tag_lock=tag_lock,
    )
    return LocalHTTPServer((host, port), handler)


def serve(paths: Paths, host: str = "127.0.0.1", port: int = 8000) -> None:
    server = create_server(paths, host=host, port=port)
    LOGGER.info(
        "local tag server listening at http://%s:%s",
        host,
        server.server_address[1],
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOGGER.info("stopping local tag server")
    finally:
        server.server_close()
