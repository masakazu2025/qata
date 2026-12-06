"""機能の形と、機能の結果の形。"""

from __future__ import annotations

import base64
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel


@dataclass(frozen=True)
class Image:
    """結果の中の画像。応答では type・mime_type・data（base64）の object になる。"""

    mime_type: str
    data: bytes


@dataclass(frozen=True)
class Feature:
    """呼び出しで実行できる機能。arguments の型で引数を確かめてから run に渡す。"""

    name: str
    arguments: type[BaseModel]
    run: Callable[[Any], object]


def encode_result(result: object) -> object:
    """機能の結果を、応答の JSON の値にする。Image は、結果そのものか配列の要素だけ。"""
    if isinstance(result, Image):
        return _encode_image(result)
    if isinstance(result, list):
        items: list[object] = list(result)  # pyright: ignore[reportUnknownArgumentType]  list の中身は JSON の値で型を決められない
        return [_encode_image(i) if isinstance(i, Image) else i for i in items]
    return result


def _encode_image(image: Image) -> dict[str, str]:
    return {
        "type": "image",
        "mime_type": image.mime_type,
        "data": base64.b64encode(image.data).decode("ascii"),
    }
