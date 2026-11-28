"""scripts/contracts.py（契約の写しの仕組み）のテスト。ネットワークは使わない。"""

from __future__ import annotations

import io
import tarfile

import pytest

import contracts

SHA = "0" * 40


def make_tar(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def test_extract_only_contracts():
    tar = make_tar(
        {
            f"qata-{SHA}/README.md": b"top",
            f"qata-{SHA}/contracts/README.md": b"c",
            f"qata-{SHA}/contracts/schemas/a.json": b"{}",
            f"qata-{SHA}/docs/contracts/x.md": b"no",
        }
    )
    assert contracts.extract_contracts(tar) == {
        "README.md": b"c",
        "schemas/a.json": b"{}",
    }


@pytest.mark.parametrize("name", ["../evil", r"..\..\evil", "C:evil", r"a\b"])
def test_extract_rejects_unsafe_paths(name):
    tar = make_tar({f"qata-{SHA}/contracts/{name}": b"x"})
    with pytest.raises(ValueError):
        contracts.extract_contracts(tar)


def test_write_rejects_paths_outside(tmp_path):
    dest = tmp_path / "contracts"
    dest.mkdir()
    (dest / "keep.txt").write_bytes(b"k")
    with pytest.raises(ValueError):
        contracts.write_local(dest, {"ok.txt": b"o", "../evil": b"x"})
    assert not (tmp_path / "evil").exists()
    assert (dest / "keep.txt").exists()


def test_extract_requires_contracts():
    with pytest.raises(ValueError):
        contracts.extract_contracts(make_tar({f"qata-{SHA}/README.md": b"x"}))


def test_diff():
    expected = {"a": b"1", "b": b"2", "c": b"3"}
    actual = {"a": b"1", "b": b"changed", "d": b"4"}
    assert contracts.diff(expected, actual) == [
        "中身が違う: b",
        "写しにない: c",
        "qata にない: d",
    ]
    assert contracts.diff(expected, dict(expected)) == []


def test_lock_round_trip():
    lock = contracts.Lock("owner/qata", SHA)
    assert contracts.parse_lock(contracts.format_lock(lock)) == lock


@pytest.mark.parametrize("commit", ["main", "0af59ce", "G" * 40])
def test_lock_requires_full_sha(commit):
    with pytest.raises(ValueError):
        contracts.parse_lock(f'repository = "o/q"\ncommit = "{commit}"\n')


@pytest.mark.parametrize("repository", ["qata", "o/q/x", "o/q?x", "o/q x", '"o/q'])
def test_lock_requires_owner_and_name(repository):
    with pytest.raises(ValueError):
        contracts.parse_lock(f"repository = '{repository}'\ncommit = '{SHA}'\n")


def test_write_and_read_local(tmp_path):
    dest = tmp_path / "contracts"
    (dest / "old").mkdir(parents=True)
    (dest / "old" / "stale.txt").write_bytes(b"x")
    files = {"README.md": b"r", "schemas/a.json": b"{}"}
    contracts.write_local(dest, files)
    assert contracts.read_local(dest) == files


def test_recorded_lock_is_valid():
    lock = contracts.parse_lock(contracts.LOCK_PATH.read_text(encoding="utf-8"))
    assert lock.repository == contracts.DEFAULT_REPOSITORY
