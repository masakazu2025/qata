"""qata-agent を起動する。

uv run qata-agent [--port 8000]
"""

from __future__ import annotations

import argparse
import errno
import logging
import socket

import uvicorn

from . import log
from .app import create_app

# 同じ端末からだけ受ける。ほかの端末から呼べる形は、認証と一緒に別の要件にする。
HOST = "127.0.0.1"
DEFAULT_PORT = 8000
MAX_PORT = 65535

# ポートが使われているときの errno。Windows では WSAEADDRINUSE（10048）になる
_ADDR_IN_USE = {errno.EADDRINUSE, getattr(errno, "WSAEADDRINUSE", errno.EADDRINUSE)}


def port(value: str) -> int:
    n = int(value)
    if not 1 <= n <= MAX_PORT:
        raise argparse.ArgumentTypeError("ポートは 1〜65535")
    return n


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="qata-agent", description="qata-agent を起動する"
    )
    parser.add_argument(
        "--port",
        type=port,
        default=DEFAULT_PORT,
        help=f"待ち受けるポート（既定は {DEFAULT_PORT}）",
    )
    return parser.parse_args(argv)


def listen(port: int) -> socket.socket:
    """待ち受けのソケットを開く。開けなければ、日本語の文を出して終了コード 1 で止まる。

    uvicorn に開かせると、英語のエラーの行を出して止まるので、先に自分で開く
    （docs/design/startup.md の BOOT-CAUSE-03・04）。
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((HOST, port))
    except OSError as e:
        sock.close()
        if e.errno in _ADDR_IN_USE:
            raise SystemExit(
                f"ポート {port} は、ほかのプロセスが使っているので待ち受けられない。"
                "そのプロセスを止めるか、--port でほかのポートを選ぶ"
            ) from None
        raise SystemExit(
            f"ポート {port} で待ち受けられない（{e.strerror or e}）。"
            "--port でほかのポートを選ぶ"
        ) from None
    return sock


# uvicorn のアクセスのログの引数の形：'%s - "%s %s HTTP/%s" %d'
# （相手・メソッド・パス・版・状態）
_ACCESS_ARGS = 5


class HideQuery(logging.Filter):
    """uvicorn のアクセスのログから、パスの ? から後ろを外す（ERR-SECRET-01）。"""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if (
            isinstance(args, tuple)
            and len(args) == _ACCESS_ARGS
            and isinstance(args[2], str)
        ):
            path = args[2].split("?", 1)[0]
            record.args = (args[0], args[1], path, args[3], args[4])
        return True


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    sock = listen(args.port)
    # uvicorn はログの設定を Config を作るときに入れるので、そのあとに足す
    # ログは log.py の形で出す（LOG-OUT-01）
    config = uvicorn.Config(
        create_app(), host=HOST, port=args.port, log_config=log.config()
    )
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, HideQuery) for f in access.filters):
        access.addFilter(HideQuery())
    # ソケットを渡すと uvicorn は待ち受けの場所を出さないので、代わりに出す
    logging.getLogger("uvicorn.error").info(
        "http://%s:%d で待ち受ける（止めるときは Ctrl+C）", HOST, args.port
    )
    try:
        uvicorn.Server(config).run(sockets=[sock])
    finally:
        sock.close()


if __name__ == "__main__":
    main()
