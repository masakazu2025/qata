"""手順の名前の決まり（契約の procedure.schema.json の name と同じ）。I/O はしない。

図や表は docs/design/procedures.md の PROC-RANGE-01・02。
"""

from __future__ import annotations

import re

MAX_NAME_CHARS = 64

# JSON Schema（ECMAScript）の \s と同じ空白。Python の \s とは、U+FEFF と U+0085 が違う
_SPACE_CODES = [
    *(0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x20, 0xA0, 0x1680),
    *range(0x2000, 0x200B),
    *(0x2028, 0x2029, 0x202F, 0x205F, 0x3000, 0xFEFF),
]
_SPACE = re.escape("".join(chr(code) for code in _SPACE_CODES))
_NAME = re.compile(
    rf"[^\u0000-\u001f\u007f/{_SPACE}]"
    rf"([^\u0000-\u001f\u007f/]*[^\u0000-\u001f\u007f/{_SPACE}])?"
)


def is_valid_name(name: str) -> bool:
    return 1 <= len(name) <= MAX_NAME_CHARS and _NAME.fullmatch(name) is not None
