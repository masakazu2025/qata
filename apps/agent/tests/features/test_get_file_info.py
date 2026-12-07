import pytest

from qata_agent.core.files import FileStat
from qata_agent.core.filetime import format_filetime
from qata_agent.core.problem import (
    FileAccessDeniedError,
    FileReadFailedError,
    InvalidPathError,
)
from qata_agent.features.get_file_info import (
    FEATURE,
    GetFileInfoArguments,
    get_file_info,
)

# 2026-12-08T01:02:03.1234567Z の FILETIME
_TICKS = 134_411_653_231_234_567


class FakeFiles:
    def __init__(self, result: FileStat | Exception) -> None:
        self._result = result
        self.calls: list[tuple[str, bool]] = []

    def read_head(self, path: str, limit: int) -> bytes:
        raise AssertionError("読まない")

    def stat(self, path: str, with_hash: bool) -> FileStat:
        self.calls.append((path, with_hash))
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def _stat(version: str | None = "1.2.3.4", sha: str | None = None) -> FileStat:
    return FileStat(
        size=42, created=_TICKS, modified=_TICKS + 10, version=version, sha256=sha
    )


def _run(files: FakeFiles, **args: object) -> dict[str, object]:
    return get_file_info(
        GetFileInfoArguments.model_validate({"path": "C:\\a.exe", **args}), files
    )


def test_INFO_SEQ_01_あるファイルの情報を返し時刻は7桁のUTCで丸めない() -> None:
    """INFO-SEQ-01、INFO-DEC-01"""
    result = _run(FakeFiles(_stat()))
    assert result == {
        "exists": True,
        "size": 42,
        "created": "2026-12-08T01:02:03.1234567Z",
        "modified": "2026-12-08T01:02:03.1234577Z",
        "version": "1.2.3.4",
        "sha256": None,
    }


def test_INFO_SEQ_01_バージョンのリソースがなければnullで成功する() -> None:
    """INFO-SEQ-01"""
    assert _run(FakeFiles(_stat(version=None)))["version"] is None


@pytest.mark.parametrize(
    ("args", "expected"),
    [({}, False), ({"hash": False}, False), ({"hash": True}, True)],
    ids=["省く", "false", "true"],
)
def test_INFO_DEC_01_ハッシュは頼まれたときだけ取る(
    args: dict[str, object], expected: bool
) -> None:
    """INFO-DEC-01。hash を常に渡す形にすると落ちる"""
    files = FakeFiles(_stat())
    _run(files, **args)
    assert files.calls == [("C:\\a.exe", expected)]


def test_INFO_DEC_02_ハッシュを頼むと小さい16進を返す() -> None:
    """INFO-DEC-02"""
    assert _run(FakeFiles(_stat(sha="ab" * 32)), hash=True)["sha256"] == "ab" * 32


@pytest.mark.parametrize("path", ["a.exe", "\\a.exe", "C:a.exe", "", "C:\\a\0.exe"])
def test_INFO_SEQ_02_絶対パスでないかNULを含めば開かずに断る(path: str) -> None:
    """INFO-SEQ-02。確かめを外すと落ちる"""
    files = FakeFiles(_stat())
    with pytest.raises(InvalidPathError):
        get_file_info(GetFileInfoArguments(path=path), files)
    assert files.calls == []


def test_INFO_SEQ_03_ないファイルとフォルダはエラーにせずexistsがfalse() -> None:
    """INFO-SEQ-03、INFO-DEC-03"""
    assert _run(FakeFiles(FileNotFoundError())) == {
        "exists": False,
        "size": None,
        "created": None,
        "modified": None,
        "version": None,
        "sha256": None,
    }


def test_INFO_SEQ_04_権限がないか排他で開かれていれば断る() -> None:
    """INFO-SEQ-04"""
    with pytest.raises(FileAccessDeniedError):
        _run(FakeFiles(PermissionError()))


def test_INFO_SEQ_05_ほかの理由で読めなければ読めないで断り中身を載せない() -> None:
    """INFO-SEQ-05"""
    with pytest.raises(FileReadFailedError) as e:
        _run(FakeFiles(OSError("secret")))
    assert e.value.detail == "読めなかった（OSError）"


@pytest.mark.parametrize(
    ("ticks", "expected"),
    [
        (0, "1601-01-01T00:00:00.0000000Z"),
        (1, "1601-01-01T00:00:00.0000001Z"),
        (_TICKS, "2026-12-08T01:02:03.1234567Z"),
    ],
)
def test_INFO_SEQ_01_時刻は100ナノ秒まで末尾Zで書く(ticks: int, expected: str) -> None:
    """INFO-SEQ-01"""
    assert format_filetime(ticks) == expected


@pytest.mark.parametrize(
    "bad",
    [{}, {"path": 1}, {"path": "C:\\a", "hash": "yes"}, {"path": "C:\\a", "x": 1}],
    ids=["pathがない", "文字でない", "hashが真偽値でない", "ほかの欄"],
)
def test_引数はpathとhashだけを通しそれ以外を断る(bad: object) -> None:
    with pytest.raises(ValueError, match=r"path|hash|extra"):
        FEATURE.arguments.model_validate(bad)
