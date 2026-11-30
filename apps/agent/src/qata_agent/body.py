"""要求の本文を JSON のオブジェクトとして読む。本文を受けるエンドポイントで共有する。

docs/design/key-press.md の KEY-BODY-01・02。
"""

from __future__ import annotations

import json
from typing import cast

from .problem import InvalidRequestError


def json_object(body: bytes) -> dict[str, object]:
    """本文を JSON のオブジェクトとして読む。読めなければ InvalidRequestError。

    文には、受けた値を入れない（ERR-SECRET-02）。
    """
    try:
        # UTF-8 だけを読む（頭の BOM は外す）。json.loads にバイト列を渡すと、
        # UTF-16・UTF-32 も読んでしまうため（KEY-BODY-01）
        data: object = json.loads(body.decode("utf-8-sig"))
    except (ValueError, RecursionError):  # KEY-BODY-01
        raise InvalidRequestError("要求の本文が JSON として読めない") from None
    if not isinstance(data, dict):  # KEY-BODY-02
        raise InvalidRequestError("要求の本文が JSON のオブジェクトでない")
    return cast(dict[str, object], data)
