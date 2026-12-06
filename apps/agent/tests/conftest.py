"""テストの共通の部品。"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict

from qata_agent.app import create_app
from qata_agent.core.feature import Feature, Image


class EchoArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: int = 0


class Recorder:
    """差し替えた機能の呼ばれ方を残す。"""

    def __init__(self) -> None:
        self.calls: list[EchoArguments] = []
        self.behavior: Callable[[], object] = lambda: Image("image/png", b"\x89PNG")

    def run(self, args: EchoArguments) -> object:
        self.calls.append(args)
        return self.behavior()


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


@dataclass(frozen=True)
class Reply:
    status_code: int
    content_type: str
    text: str

    def json(self) -> Any:
        return json.loads(self.text)


class Client:
    """TestClient を、型の分かる形で包む。"""

    def __init__(self, recorder: Recorder) -> None:
        feature = Feature("echo", EchoArguments, recorder.run)
        self._client: Any = TestClient(
            create_app({"echo": feature}), raise_server_exceptions=False
        )

    def request(
        self,
        method: str,
        path: str,
        content: str | bytes | Iterable[bytes] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Reply:
        res: Any = self._client.request(method, path, content=content, headers=headers)
        return Reply(res.status_code, res.headers.get("content-type", ""), res.text)


@pytest.fixture
def client(recorder: Recorder) -> Client:
    return Client(recorder)
