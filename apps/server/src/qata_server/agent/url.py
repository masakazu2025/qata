"""qata-agent の場所を確かめる。

図や表は docs/design/startup.md（BOOT-RANGE・BOOT-MSG）。
"""

from __future__ import annotations

import re
from urllib.parse import SplitResult, urlsplit

import httpx

DEFAULT_AGENT_URL = "http://127.0.0.1:8000"


MAX_PORT = 65535

UNREADABLE = (
    "qata-agent の場所を URL として読めない（ポートは数字、IPv6 は [ ] で囲む）"
)
PORT_OUT_OF_RANGE = "qata-agent の場所のポートは 1〜65535 にする"


def normalize_agent_url(url: str) -> str:
    """qata-agent の場所を確かめ、末尾の / を除いて返す。使えなければ ValueError。

    エラーの文には、入れた URL を一部も出さない。秘密がどこに入っていても漏らさないため
    （docs/design/startup.md の「場所の誤りの文」）。
    """
    url = url.strip()
    _refuse_secret_marks(url)
    try:
        parts = urlsplit(url)
    except ValueError:
        # 元の例外の文には URL が入りうるので、つながない
        raise ValueError(UNREADABLE) from None
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise ValueError(
            "qata-agent の場所は、http:// か https:// で始まり、"
            "名前（ホスト）のある URL にする"
        )
    _check_port(parts)
    if any(c.isspace() for c in url):
        raise ValueError("qata-agent の場所に空白は入れない")
    try:
        httpx.URL(url)
    except httpx.InvalidURL:
        raise ValueError(UNREADABLE) from None
    return url.rstrip("/")


def _refuse_secret_marks(url: str) -> None:
    """秘密の区切りは、URL として読む前に、文字にあるかどうかだけで見る。

    秘密に # や ? が入ると、読んだときに区切りを取りちがえるため。
    """
    has_at = "@" in url
    has_query = "?" in url or "#" in url
    if has_at and has_query:
        raise ValueError(
            "qata-agent の場所に、ユーザー名やパスワード（…@）や、? や # は付けない"
        )
    if has_at:
        raise ValueError("qata-agent の場所に、ユーザー名やパスワード（…@）は付けない")
    if has_query:
        raise ValueError("qata-agent の場所に ? や # は付けない")


def _check_port(parts: SplitResult) -> None:
    try:
        port = parts.port
    except ValueError:
        # urlsplit は 65535 を超える数字も読めないとするので、数字なら範囲の外と書く
        if re.search(r":[0-9]+$", parts.netloc):
            raise ValueError(PORT_OUT_OF_RANGE) from None
        raise ValueError(UNREADABLE) from None
    if port is not None and not 1 <= port <= MAX_PORT:
        raise ValueError(PORT_OUT_OF_RANGE)
