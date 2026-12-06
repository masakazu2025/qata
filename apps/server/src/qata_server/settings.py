"""起動の引数。値の誤りは、入れた値を文に載せずに断る（URL に秘密が入りうるため）。"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from urllib.parse import urlsplit

HOST = "127.0.0.1"
DEFAULT_PORT = 8100
DEFAULT_AGENT_URL = "http://127.0.0.1:8101"
MAX_PORT = 65535


@dataclass(frozen=True)
class Settings:
    port: int = DEFAULT_PORT
    agent_url: str = DEFAULT_AGENT_URL


def port(value: str) -> int:
    try:
        n = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("ポートは 1〜65535 の整数") from None
    if not 1 <= n <= MAX_PORT:
        raise argparse.ArgumentTypeError("ポートは 1〜65535")
    return n


def agent_url(value: str) -> str:
    """http://host[:port] だけを受ける。ユーザー名・パスワード・パス・? ・# は断る。"""
    reason = "agent-url は http:// か https:// で始まる、ホストとポートだけの URL"
    try:
        parts = urlsplit(value)
        _ = parts.port  # 範囲外・数字でないポートは ValueError
    except ValueError:
        raise argparse.ArgumentTypeError(reason) from None
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise argparse.ArgumentTypeError(reason)
    if parts.username is not None or parts.password is not None:
        raise argparse.ArgumentTypeError("agent-url にユーザー名・パスワードは置けない")
    if parts.query or parts.fragment or "?" in value or "#" in value:
        raise argparse.ArgumentTypeError("agent-url に ? と # は置けない")
    if parts.path not in ("", "/"):
        raise argparse.ArgumentTypeError("agent-url にパスは置けない")
    return value.rstrip("/")


def parse_args(argv: list[str] | None = None) -> Settings:
    parser = argparse.ArgumentParser(
        prog="qata-server", description="qata-server を起動する"
    )
    parser.add_argument(
        "--port",
        type=port,
        default=DEFAULT_PORT,
        help=f"MCP を待ち受けるポート（既定は {DEFAULT_PORT}）",
    )
    parser.add_argument(
        "--agent-url",
        type=agent_url,
        default=DEFAULT_AGENT_URL,
        help=f"呼ぶ先の qata-agent の URL（既定は {DEFAULT_AGENT_URL}）",
    )
    args = parser.parse_args(argv)
    return Settings(port=args.port, agent_url=args.agent_url)
