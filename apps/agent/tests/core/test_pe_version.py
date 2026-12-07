from collections.abc import Callable

import pytest

from qata_agent.core.pe_version import fixed_version


def _reader(data: bytes) -> Callable[[int, int], bytes]:
    return lambda offset, size: data[offset : offset + size]


@pytest.mark.parametrize(
    "data",
    [b"", b"MZ", b"hello" * 100, b"MZ" + b"\0" * 62, b"MZ" + b"\xff" * 200],
    ids=["空", "短い", "PEでない", "PEの印がない", "壊れた値"],
)
def test_INFO_SEQ_01_PEでない壊れたファイルはエラーにせずバージョンなしにする(
    data: bytes,
) -> None:
    """INFO-SEQ-01"""
    assert fixed_version(_reader(data)) is None
