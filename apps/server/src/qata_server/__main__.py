"""qata-server を起動する。

uv run qata-server [--port 8100] [--agent-url http://127.0.0.1:8000]
"""

from __future__ import annotations

import argparse
import os
import re
import sys

import uvicorn

from . import log
from .agent import DEFAULT_AGENT_URL, AgentClient, normalize_agent_url
from .app import create_app
from .operations.key_names import KEY_NAME_SCHEMA_NAME, KeyNamesError, key_names

# 同じ端末からだけ受ける。ほかの端末から呼べる形は、認証と一緒に別の要件にする。
HOST = "127.0.0.1"
DEFAULT_PORT = 8100
AGENT_URL_ENV = "QATA_AGENT_URL"
MAX_PORT = 65535


def port(value: str) -> int:
    # 半角の数字だけを受ける（int は +・_・空白・全角の数字も読むので、先に確かめる）。
    # ValueError は、argparse が「invalid port value」にする
    if not re.fullmatch(r"[0-9]+", value):
        raise ValueError(value)
    n = int(value)
    if not 1 <= n <= MAX_PORT:
        raise argparse.ArgumentTypeError("ポートは 1〜65535")
    return n


def agent_url(value: str) -> str:
    try:
        return normalize_agent_url(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def parse_args(
    argv: list[str] | None = None, environ: dict[str, str] | None = None
) -> argparse.Namespace:
    env = os.environ if environ is None else environ
    parser = argparse.ArgumentParser(
        prog="qata-server", description="qata-server を起動する"
    )
    parser.add_argument(
        "--port",
        type=port,
        default=DEFAULT_PORT,
        help=f"待ち受けるポート（既定は {DEFAULT_PORT}）",
    )
    parser.add_argument(
        "--agent-url",
        type=agent_url,
        default=None,
        help=(
            f"qata-agent の場所（既定は環境変数 {AGENT_URL_ENV}、"
            f"なければ {DEFAULT_AGENT_URL}）"
        ),
    )
    args = parser.parse_args(argv)
    if args.agent_url is None:
        # 空の環境変数は、設定していないものとして扱う
        value = env.get(AGENT_URL_ENV, "").strip()
        try:
            args.agent_url = normalize_agent_url(value or DEFAULT_AGENT_URL)
        except ValueError as exc:
            parser.error(f"環境変数 {AGENT_URL_ENV}：{exc}")
    return args


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    try:
        # 契約のキーの名前の一覧を、待ち受ける前に読む（docs/design/press-key.md の
        # KEY-CAUSE-05）。読めなければ止まる
        key_names()
    except KeyNamesError as exc:
        print(
            f"qata-server: キーの名前の一覧（{KEY_NAME_SCHEMA_NAME}）を読めない：{exc}",
            file=sys.stderr,
        )
        sys.exit(2)
    log.setup()
    # ログは log.setup() の形で出す。uvicorn の既定の形に付け直させない（LOG-FORM-08）
    uvicorn.run(
        create_app(AgentClient(args.agent_url)),
        host=HOST,
        port=args.port,
        log_config=None,
    )


if __name__ == "__main__":
    main()
