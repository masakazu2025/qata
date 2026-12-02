"""画面のファイル（qata-web をビルドしたもの）を、/ から配る。

図や表は docs/design/web-files.md（WEB）。作り方の理由は docs/adr/0021。
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

import anyio.to_thread
from starlette.datastructures import URLPath
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.routing import BaseRoute, Match, NoMatchFound
from starlette.types import Receive, Scope, Send

logger = logging.getLogger(__name__)

# web_files.py -> qata_server -> src -> server -> apps
WEB_DIR = Path(__file__).resolve().parents[3] / "web" / "dist"
INDEX = "index.html"
API_PREFIX = "/api/"
ALLOWED_METHODS = ("GET", "HEAD")

# OS の設定（Windows のレジストリ）を読まず、ここの表で決める（WEB-HEAD-05）
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json",
    ".map": "application/json",
    ".txt": "text/plain; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
}
OTHER_TYPE = "application/octet-stream"

HEADERS = {
    # ほかのサイトのページに埋め込ませない（クリックジャッキング）
    "Content-Security-Policy": "frame-ancestors 'none'",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-cache",
}


def warn_if_not_built(root: Path) -> None:
    """画面のファイルがなければ、起動のログに出す（WEB-STATE）。絶対パスは出さない。"""
    if find_file(root, "/") is None:
        logger.warning(
            "画面のファイル（apps/web/dist）がない。apps/web で npm run build する"
        )


def find_file(root: Path, url_path: str) -> Path | None:
    """url_path のファイル。/ は index.html。なければ None。

    呼ばれたパスはファイルのパスにつなげず、一段ごとに、フォルダの中の名前と
    一文字も違わないものを取る（WEB-PATH-05・06）。
    """
    if not url_path.startswith("/"):
        return None
    parts = [INDEX] if url_path == "/" else url_path[1:].split("/")
    current = root
    try:
        for part in parts:
            with os.scandir(current) as entries:
                found = next((one for one in entries if one.name == part), None)
            if found is None:
                return None
            current = Path(found.path)
        return current if current.is_file() else None
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as exc:
        # 例外の文には場所が入るので、型だけ出す（WEB-CAUSE-03）
        logger.warning("画面のファイルを探せない（%s）", type(exc).__name__)
        return None


class WebFilesRoute(BaseRoute):
    """あるファイルのパスだけに当たる。ないパスは、ほかに当たらなければ 404。"""

    def __init__(self, root: Path) -> None:
        self.root = root

    def matches(self, scope: Scope) -> tuple[Match, Scope]:
        if scope["type"] != "http" or scope["path"].startswith(API_PREFIX):
            return Match.NONE, {}
        file = find_file(self.root, scope["path"])
        if file is None:
            return Match.NONE, {}
        if scope["method"] not in ALLOWED_METHODS:
            return Match.PARTIAL, {}  # handle() が 405 にする
        return Match.FULL, {"web_file": file}

    def url_path_for(self, name: str, /, **path_params: object) -> URLPath:
        raise NoMatchFound(name, path_params)  # 名前から URL は作らない

    async def handle(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["method"] not in ALLOWED_METHODS:
            raise HTTPException(405, headers={"Allow": ", ".join(ALLOWED_METHODS)})
        file: Path = scope["web_file"]
        try:
            content = await anyio.to_thread.run_sync(file.read_bytes)
        except OSError as exc:
            # 探した後で消えた・読めない（WEB-CAUSE-02・03）
            logger.warning("画面のファイルを読めない（%s）", type(exc).__name__)
            raise HTTPException(404) from exc
        media_type = CONTENT_TYPES.get(file.suffix.lower(), OTHER_TYPE)
        response = Response(content, headers={**HEADERS, "Content-Type": media_type})
        await response(scope, receive, send)
