"""REST のパスが受け付けないメソッドを、405 と Allow にする（REST-ROUTE-04）。

Starlette は、同じパスにルートがいくつもあると、最初の一つのメソッドだけを Allow に
入れる。パスごとのメソッドをルートから集めて、REST のルートの前で確かめる。
"""

from __future__ import annotations

import re

from fastapi import APIRouter
from fastapi.routing import APIRoute
from starlette.datastructures import URLPath
from starlette.exceptions import HTTPException
from starlette.routing import BaseRoute, Match, NoMatchFound
from starlette.types import Receive, Scope, Send

# Allow に並べる順
ORDER = ("GET", "POST", "PUT", "PATCH", "DELETE")


class MethodNotAllowedRoute(BaseRoute):
    """routers のパスに、どのルートも受け付けないメソッドが来たときだけ当たる。"""

    def __init__(self, *routers: APIRouter) -> None:
        self._paths: dict[re.Pattern[str], set[str]] = {}
        for router in routers:
            for route in router.routes:
                if isinstance(route, APIRoute):
                    methods = self._paths.setdefault(route.path_regex, set())
                    methods.update(route.methods or ())

    def matches(self, scope: Scope) -> tuple[Match, Scope]:
        if scope["type"] != "http":
            return Match.NONE, {}
        for pattern, methods in self._paths.items():
            if pattern.match(scope["path"]):
                if scope["method"] in methods:
                    break
                allow = ", ".join(one for one in ORDER if one in methods)
                return Match.FULL, {"allow": allow}
        return Match.NONE, {}

    def url_path_for(self, name: str, /, **path_params: object) -> URLPath:
        raise NoMatchFound(name, path_params)  # 名前から URL は作らない

    async def handle(self, scope: Scope, receive: Receive, send: Send) -> None:
        raise HTTPException(405, headers={"Allow": scope["allow"]})
