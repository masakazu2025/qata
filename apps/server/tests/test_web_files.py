"""画面のファイルを配る。仮のフォルダを、画面のファイルの場所にする。

図や表は docs/design/web-files.md（WEB）。
"""

from __future__ import annotations

import os
from collections.abc import MutableMapping
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI

from qata_server import __main__ as entry
from qata_server.web_files import WEB_DIR

from .rest.helpers import build

HTML = "<!doctype html><title>q</title>"


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    root = tmp_path / "dist"
    (root / "assets").mkdir(parents=True)
    (root / "api").mkdir()
    (root / "index.html").write_text(HTML, encoding="utf-8")
    (root / "assets" / "app.js").write_text("let a", encoding="utf-8")
    (root / "assets" / "data.unknown").write_bytes(b"\x00")
    (root / "api" / "nothing").write_text("x", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("SECRET", encoding="utf-8")
    return root


async def call(
    app: FastAPI, path: str, method: str = "GET", query: bytes = b""
) -> tuple[int, dict[str, str], bytes]:
    """パスを書き換えられないように、ASGI で直接呼ぶ。path はデコードした後のもの。"""
    scope: dict[str, Any] = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": query,
        "root_path": "",
        "headers": [(b"host", b"127.0.0.1:8100")],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8100),
    }
    sent: list[MutableMapping[str, Any]] = []

    async def receive() -> MutableMapping[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(message)

    await app(scope, receive, send)
    head = {k.decode(): v.decode() for k, v in sent[0]["headers"]}
    return sent[0]["status"], head, b"".join(m.get("body", b"") for m in sent[1:])


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("path", "body", "content_type"),
    [
        pytest.param("/", HTML.encode(), "text/html; charset=utf-8", id="WEB-PATH-01"),
        pytest.param(
            "/index.html", HTML.encode(), "text/html; charset=utf-8", id="WEB-PATH-02"
        ),
        pytest.param(
            "/assets/app.js", b"let a", "text/javascript; charset=utf-8",
            id="WEB-HEAD-05",
        ),
        pytest.param(
            "/assets/data.unknown", b"\x00", "application/octet-stream",
            id="WEB-HEAD-06",
        ),
    ],
)  # fmt: skip
async def test_served(dist: Path, path: str, body: bytes, content_type: str):
    """WEB-HEAD-01、WEB-HEAD-02、WEB-HEAD-03、WEB-HEAD-04

    あるファイルは、種類と、埋め込ませないヘッダーを付けて返す（番号は id も）。
    """
    status, headers, got = await call(build(web_dir=dist), path)
    assert (status, got) == (200, body)
    assert headers["content-type"] == content_type
    assert headers["content-security-policy"] == "frame-ancestors 'none'"
    assert headers["x-frame-options"] == "DENY"
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["cache-control"] == "no-cache"


@pytest.mark.anyio
@pytest.mark.parametrize(
    "path",
    [
        pytest.param("/nothing", id="WEB-PATH-03"),
        pytest.param("/procedures/W", id="WEB-PATH-03-no-rewrite"),
        pytest.param("/assets", id="WEB-PATH-04"),
        pytest.param("/assets/", id="WEB-PATH-04-slash"),
        pytest.param("/index.html/", id="WEB-PATH-04-file"),
        pytest.param("//index.html", id="WEB-PATH-04-double"),
        pytest.param("/../secret.txt", id="WEB-PATH-05"),
        pytest.param("/assets/../../secret.txt", id="WEB-PATH-05-nested"),
        pytest.param("/..\\secret.txt", id="WEB-PATH-05-backslash"),
        pytest.param("/assets\\app.js", id="WEB-PATH-05-inner-backslash"),
        pytest.param("/C:/Windows/win.ini", id="WEB-PATH-05-drive"),
        pytest.param("/index.html\x00", id="WEB-PATH-05-nul"),
        pytest.param("/INDEX.HTML", id="WEB-PATH-06"),
        pytest.param("/index.html.", id="WEB-PATH-06-dot"),
        pytest.param("/index.html ", id="WEB-PATH-06-space"),
        pytest.param("/index.html::$DATA", id="WEB-PATH-06-stream"),
    ],
)
async def test_not_served(dist: Path, path: str):
    """ないパスと、別の書き方は 404（番号は id）。"""
    status, _, body = await call(build(web_dir=dist), path)
    assert status == 404
    assert b'"code":"not_found"' in body


@pytest.mark.anyio
async def test_head_and_query(dist: Path):
    """WEB-PATH-07、WEB-PATH-11：HEAD は 200。問い合わせの文字列は見ない。"""
    app = build(web_dir=dist)
    status, headers, _ = await call(app, "/index.html", "HEAD")
    assert status == 200
    assert headers["content-length"] == str(len(HTML))
    status, _, body = await call(app, "/index.html", query=b"x=1")
    assert (status, body) == (200, HTML.encode())


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        pytest.param("POST", "/", 405, id="WEB-PATH-08"),
        pytest.param("OPTIONS", "/assets/app.js", 405, id="WEB-PATH-08-options"),
        pytest.param("POST", "/nothing", 404, id="WEB-PATH-09"),
        pytest.param("GET", "/api/nothing", 404, id="WEB-PATH-10"),
        pytest.param("POST", "/api/nothing", 404, id="WEB-PATH-10-post"),
    ],
)
async def test_methods(dist: Path, method: str, path: str, status: int):
    """受け付けないメソッドと、/api/ の下（番号は id）。"""
    found, headers, body = await call(build(web_dir=dist), path, method)
    assert found == status
    if status == 405:
        assert headers["allow"] == "GET, HEAD"
        assert b"method_not_allowed" in body
    else:
        assert b"not_found" in body


WARNING = "画面のファイル（apps/web/dist）がない。apps/web で npm run build する"


@pytest.mark.anyio
@pytest.mark.parametrize(
    "files",
    [
        pytest.param(None, id="WEB-STATE-01"),
        pytest.param(["other.js"], id="WEB-STATE-02"),
    ],
)
async def test_not_built(tmp_path: Path, files: list[str] | None, log_lines: Any):
    """WEB-CAUSE-01：なくても組み立てられ、/ は 404、警告を出す（番号は id も）。"""
    root = tmp_path / "dist"
    if files is not None:
        root.mkdir()
        for name in files:
            (root / name).write_text("x", encoding="utf-8")
    app = build(web_dir=root)
    status, _, _ = await call(app, "/")
    assert status == 404
    assert (await call(app, "/api/procedures"))[0] == 200
    [warning] = [line for line in log_lines() if " WARNING " in line]
    assert warning.endswith(WARNING)
    assert str(tmp_path) not in "\n".join(log_lines())


@pytest.mark.anyio
async def test_built(dist: Path, log_lines: Any):
    """WEB-STATE-03：index.html があれば、警告を出さない。"""
    build(web_dir=dist)
    assert [line for line in log_lines() if " WARNING " in line] == []


@pytest.mark.anyio
async def test_built_after_start(tmp_path: Path):
    """WEB-STATE-04：起動の後でできたファイルも、起動し直さずに配る。"""
    root = tmp_path / "dist"
    app = build(web_dir=root)
    assert (await call(app, "/"))[0] == 404
    root.mkdir()
    (root / "index.html").write_text(HTML, encoding="utf-8")
    assert (await call(app, "/"))[0] == 200


@pytest.mark.anyio
async def test_file_disappears(
    dist: Path, monkeypatch: pytest.MonkeyPatch, log_lines: Any
):
    """WEB-CAUSE-02：探した後で読めなくなったら 404 と警告。"""

    def gone(self: Path) -> bytes:
        raise FileNotFoundError(str(self))

    app = build(web_dir=dist)
    monkeypatch.setattr(Path, "read_bytes", gone)
    status, _, _ = await call(app, "/")
    assert status == 404
    assert "画面のファイルを読めない（FileNotFoundError）" in "\n".join(log_lines())
    assert str(dist) not in "\n".join(log_lines())


@pytest.mark.anyio
async def test_folder_cannot_be_read(
    dist: Path, monkeypatch: pytest.MonkeyPatch, log_lines: Any
):
    """WEB-CAUSE-03：フォルダが読めなければ 404 と警告。場所は出さない。"""
    app = build(web_dir=dist)

    def denied(path: object) -> None:
        raise PermissionError(str(path))

    monkeypatch.setattr(os, "scandir", denied)
    status, _, _ = await call(app, "/")
    assert status == 404
    assert "画面のファイルを探せない（PermissionError）" in "\n".join(log_lines())
    assert str(dist) not in "\n".join(log_lines())


def test_main_serves_the_checked_out_dist(monkeypatch: pytest.MonkeyPatch):
    """WEB-PATH-01：起動するときは、チェックアウトした apps/web/dist を配る。"""
    seen: dict[str, Any] = {}

    def fake_create_app(*args: Any, **kwargs: Any) -> object:
        seen.update(kwargs)
        return object()

    def fake_run(*args: Any, **kwargs: Any) -> None:
        pass

    monkeypatch.setattr(entry, "create_app", fake_create_app)
    monkeypatch.setattr(entry.uvicorn, "run", fake_run)
    entry.main([])
    assert seen["web_dir"] == WEB_DIR
    assert Path(__file__).resolve().parents[2] / "web" / "dist" == WEB_DIR
