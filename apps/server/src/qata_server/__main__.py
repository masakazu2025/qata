"""qata-server を起動する。

uv run qata-server [--port 8100] [--agent-url http://127.0.0.1:8101]
"""

from __future__ import annotations

import uvicorn

from qata_server import log
from qata_server.app import create_app
from qata_server.settings import HOST, parse_args


def main(argv: list[str] | None = None) -> None:
    settings = parse_args(argv)
    config = uvicorn.Config(
        create_app(settings),
        host=HOST,
        port=settings.port,
        log_config=log.config(),
        access_log=False,
    )
    uvicorn.Server(config).run()


if __name__ == "__main__":
    main()
