"""qata-agent を起動する。

uv run qata-agent [--port 8101]
"""

from __future__ import annotations

import argparse
import errno
import socket

import uvicorn

from .app import create_app
from .runtime import log

# 同じ端末からだけ受ける
HOST = "127.0.0.1"
# 契約の既定のポート
DEFAULT_PORT = 8101
MAX_PORT = 65535

# Windows では WSAEADDRINUSE（10048）。errno.EADDRINUSE の値とは違うので両方を見る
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
    """待ち受けのソケットを開く。開けなければ理由を一行出して終了コード 1 で止まる。

    理由は docs/adr/0002。
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((HOST, port))
    except OSError as e:
        sock.close()
        if e.errno in _ADDR_IN_USE:
            reason = "ほかのプロセスが使っているので待ち受けられない"
        else:
            reason = f"待ち受けられない（{e.strerror or type(e).__name__}）"
        raise SystemExit(
            f"ポート {port} は{reason}。--port でほかのポートを選ぶ"
        ) from None
    return sock


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    sock = listen(args.port)
    config = uvicorn.Config(
        create_app(),
        host=HOST,
        port=args.port,
        log_config=log.config(),
        access_log=False,
    )
    try:
        uvicorn.Server(config).run(sockets=[sock])
    finally:
        sock.close()


if __name__ == "__main__":
    main()
