"""長いパスの形に直すことを確かめるもの。"""

import sys

import pytest

from qata_agent.windows.files import extended_path

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows だけ")


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("C:\\a\\b.log", "\\\\?\\C:\\a\\b.log"),
        ("C:/a/../b.log", "\\\\?\\C:\\b.log"),
        ("\\\\host\\s\\b.log", "\\\\?\\UNC\\host\\s\\b.log"),
        ("\\\\?\\C:\\b.log", "\\\\?\\C:\\b.log"),
    ],
)
def test_WRITE_SEQ_01_長いパスの形に直す(path: str, expected: str) -> None:
    """WRITE-SEQ-01"""
    assert extended_path(path) == expected
