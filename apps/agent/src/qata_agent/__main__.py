"""qata-agent を起動する。

uv run qata-agent [--port 8000]
"""

from __future__ import annotations

import argparse

import uvicorn

from .app import create_app

# 同じ端末からだけ受ける。ほかの端末から呼べる形は、認証と一緒に別の要件にする。
HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def port(value: str) -> int:
    n = int(value)
    if not 1 <= n <= 65535:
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


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    uvicorn.run(create_app(), host=HOST, port=args.port)


if __name__ == "__main__":
    main()
