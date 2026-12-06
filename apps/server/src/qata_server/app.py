"""アプリを組み立てる。インターフェースを差し込むだけ。"""

from __future__ import annotations

import httpx
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette

from qata_server.agent.client import AgentClient
from qata_server.browser_guard import BrowserGuard
from qata_server.mcp.server import build_server
from qata_server.settings import Settings


def create_app(
    settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None
) -> Starlette:
    client = AgentClient(settings.agent_url, transport=transport)
    # Origin の確かめは BrowserGuard が持つ。
    # ライブラリのものは、ポートのない出どころを断る
    app = build_server(client).streamable_http_app(
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False
        ),
    )
    app.add_middleware(BrowserGuard)
    return app
