"""起動の、手順の保存先。図や表は docs/design/procedure-store.md。"""

from __future__ import annotations

from pathlib import Path

import pytest

from qata_server import __main__ as entry


def test_db_file_resolution(tmp_path: Path):
    """STORE-PATH-01、STORE-PATH-02、STORE-PATH-03、STORE-PATH-04：保存先の決まり方。"""
    default = Path.home() / ".qata" / "qata-server.db"
    arg = tmp_path / "arg.db"
    env = tmp_path / "env.db"
    assert entry.parse_args([], environ={}).db_file == default
    assert entry.parse_args([], environ={"QATA_DB_FILE": "  "}).db_file == default
    assert entry.parse_args([], environ={"QATA_DB_FILE": str(env)}).db_file == env
    both = entry.parse_args(["--db-file", str(arg)], environ={"QATA_DB_FILE": str(env)})
    assert both.db_file == arg
    assert entry.parse_args(["--db-file", str(arg)], environ={}).db_file == arg


def test_empty_db_file_stops(capsys: pytest.CaptureFixture[str]):
    """STORE-PATH-05：--db-file が空なら止まる。"""
    with pytest.raises(SystemExit) as info:
        entry.parse_args(["--db-file", " "], environ={"QATA_DB_FILE": "x"})
    assert info.value.code == 2
    assert "--db-file" in capsys.readouterr().err


@pytest.mark.parametrize("via", ["--db-file", "QATA_DB_FILE"])
def test_unopenable_db_stops_before_listening(
    via: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    """STORE-CAUSE-01：保存先を開けなければ、待ち受ける前に止まる。場所は出さない。"""
    folder = tmp_path / "folder-name"
    folder.mkdir()  # 場所がフォルダなので開けない
    argv: list[str] = []
    if via == "--db-file":
        argv = ["--db-file", str(folder)]
    else:
        monkeypatch.setenv("QATA_DB_FILE", str(folder))
    started: list[bool] = []

    def fake_run(*args: object, **kwargs: object) -> None:
        started.append(True)

    monkeypatch.setattr(entry.uvicorn, "run", fake_run)
    monkeypatch.delenv("QATA_AGENT_URL", raising=False)
    with pytest.raises(SystemExit) as info:
        entry.main(argv)
    assert info.value.code == 2
    err = capsys.readouterr().err
    assert err == (
        f"qata-server: 手順の保存先（{via}）を開けない："
        "フォルダやファイルを作れない、または書けない\n"
    )
    assert "folder-name" not in err
    assert started == []


def test_default_place_is_named_in_the_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    """STORE-CAUSE-01：既定の場所のときは、その名前で知らせる。"""
    folder = tmp_path / "default-folder"
    folder.mkdir()
    monkeypatch.delenv("QATA_DB_FILE", raising=False)
    monkeypatch.delenv("QATA_AGENT_URL", raising=False)
    monkeypatch.setattr(entry, "default_db_file", lambda: folder)
    with pytest.raises(SystemExit):
        entry.main([])
    assert "手順の保存先（既定の場所）を開けない" in capsys.readouterr().err
