"""qata-server を起動する。

uv run qata-server [--port 8100] [--agent-url http://127.0.0.1:8000] [--db-file FILE]
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import uvicorn

from . import log
from .agent import DEFAULT_AGENT_URL, AgentClient, normalize_agent_url
from .app import create_app
from .db import DatabaseError, open_database
from .operations.key_names import KEY_NAME_SCHEMA_NAME, KeyNamesError, key_names
from .web_files import WEB_DIR

# 同じ端末からだけ受ける。ほかの端末から呼べる形は、認証と一緒に別の要件にする。
HOST = "127.0.0.1"
DEFAULT_PORT = 8100
AGENT_URL_ENV = "QATA_AGENT_URL"
DB_FILE_ENV = "QATA_DB_FILE"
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


def default_db_file() -> Path:
    """手順の保存先の既定。リポジトリの外（手順に画面の位置などが入るため）。"""
    return Path.home() / ".qata" / "qata-server.db"


def db_file(value: str) -> Path:
    if not value.strip():
        raise argparse.ArgumentTypeError("保存先の場所が空")
    return Path(value.strip())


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
    parser.add_argument(
        "--db-file",
        type=db_file,
        default=None,
        help=(
            f"手順の保存先のファイル（既定は環境変数 {DB_FILE_ENV}、"
            "なければホームの下の .qata/qata-server.db）"
        ),
    )
    args = parser.parse_args(argv)
    # 設定の名前は、保存先を開けないときの文に使う（場所は出さない）
    args.db_source = "--db-file"
    if args.db_file is None:
        value = env.get(DB_FILE_ENV, "").strip()
        args.db_file = Path(value) if value else default_db_file()
        args.db_source = DB_FILE_ENV if value else "既定の場所"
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
    try:
        engine = open_database(args.db_file)
    except DatabaseError as exc:
        print(
            f"qata-server: 手順の保存先（{args.db_source}）を開けない：{exc}",
            file=sys.stderr,
        )
        sys.exit(2)
    log.setup()
    # ログは log.setup() の形で出す。uvicorn の既定の形に付け直させない（LOG-FORM-08）
    uvicorn.run(
        create_app(AgentClient(args.agent_url), engine, web_dir=WEB_DIR),
        host=HOST,
        port=args.port,
        log_config=None,
    )


if __name__ == "__main__":
    main()
