"""qata-server を起動する。

uv run qata-server [--port 8100] [--agent-url http://127.0.0.1:8101]
"""

from __future__ import annotations

import uvicorn

from qata_server import log
from qata_server.app import create_app
from qata_server.settings import HOST, Settings, parse_args


def build_config(settings: Settings) -> uvicorn.Config:
    return uvicorn.Config(
        create_app(settings),
        host=HOST,
        port=settings.port,
        log_config=log.config(),
        access_log=False,
    )


def main(argv: list[str] | None = None) -> None:
    uvicorn.Server(build_config(parse_args(argv))).run()


if __name__ == "__main__":
    main()
