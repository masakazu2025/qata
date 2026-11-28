"""qata の contracts/ の写しを作り直す・確かめる。

    uv run python scripts/contracts.py check
        写しが contracts.lock の版と同じか確かめる
    uv run python scripts/contracts.py sync <commit>
        qata の <commit> から写し直し、contracts.lock を書き換える

<commit> は qata のコミットの完全な SHA（40 桁）。
"""

from __future__ import annotations

import argparse
import io
import re
import shutil
import sys
import tarfile
import tomllib
import urllib.request
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
LOCK_PATH = ROOT / "contracts.lock"
DEST = ROOT / "contracts"
DEFAULT_REPOSITORY = "masakazu2025/qata"
SOURCE_DIR = "contracts"

_SHA = re.compile(r"^[0-9a-f]{40}$")
_REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
# 写すファイルのパスの各部分。\ や : など、Windows で別の意味になる文字は許さない
_PART = re.compile(r"^[A-Za-z0-9_.-]+$")


@dataclass(frozen=True)
class Lock:
    repository: str
    commit: str


def parse_lock(text: str) -> Lock:
    data = tomllib.loads(text)
    lock = Lock(repository=str(data["repository"]), commit=str(data["commit"]))
    if not _SHA.match(lock.commit):
        raise ValueError(f"commit が 40 桁の SHA ではない: {lock.commit}")
    if not _REPOSITORY.match(lock.repository):
        raise ValueError(
            f"repository が <owner>/<name> の形ではない: {lock.repository}"
        )
    return lock


def format_lock(lock: Lock) -> str:
    return (
        "# qata の contracts/ を写した版。\n"
        "# scripts/contracts.py sync が書く。手で直さない。\n"
        f'repository = "{lock.repository}"\n'
        f'commit = "{lock.commit}"\n'
    )


def extract_contracts(tar_gz: bytes) -> dict[str, bytes]:
    """GitHub のアーカイブ（tar.gz）から contracts/ の下のファイルを取り出す。

    戻り値のキーは contracts/ からの相対パス（/ 区切り）。
    """
    files: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(tar_gz), mode="r:gz") as tar:
        for member in tar.getmembers():
            if not member.isfile():
                continue
            parts = PurePosixPath(member.name).parts
            # 先頭は <repo>-<commit>/ になっている
            if len(parts) < 3 or parts[1] != SOURCE_DIR:
                continue
            rel = parts[2:]
            if any(p in (".", "..") or not _PART.match(p) for p in rel):
                raise ValueError(f"アーカイブに不正なパスがある: {member.name}")
            f = tar.extractfile(member)
            if f is None:
                continue
            files["/".join(rel)] = f.read()
    if not files:
        raise ValueError(f"アーカイブに {SOURCE_DIR}/ がない")
    return files


def fetch_contracts(lock: Lock) -> dict[str, bytes]:
    url = f"https://codeload.github.com/{lock.repository}/tar.gz/{lock.commit}"
    with urllib.request.urlopen(url, timeout=60) as res:
        return extract_contracts(res.read())


def read_local(dest: Path) -> dict[str, bytes]:
    if not dest.is_dir():
        return {}
    return {
        p.relative_to(dest).as_posix(): p.read_bytes()
        for p in sorted(dest.rglob("*"))
        if p.is_file()
    }


def diff(expected: dict[str, bytes], actual: dict[str, bytes]) -> list[str]:
    """違いを人が読める行で返す。同じなら空。"""
    lines: list[str] = []
    for path in sorted(expected.keys() | actual.keys()):
        if path not in actual:
            lines.append(f"写しにない: {path}")
        elif path not in expected:
            lines.append(f"qata にない: {path}")
        elif expected[path] != actual[path]:
            lines.append(f"中身が違う: {path}")
    return lines


def write_local(dest: Path, files: dict[str, bytes]) -> None:
    root = dest.resolve()
    targets = {rel: (root / rel).resolve() for rel in files}
    for rel, path in targets.items():
        if not path.is_relative_to(root) or path == root:
            raise ValueError(f"contracts/ の外に書こうとした: {rel}")
    if dest.exists():
        shutil.rmtree(dest)
    for rel, data in files.items():
        path = targets[rel]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def check() -> int:
    lock = parse_lock(LOCK_PATH.read_text(encoding="utf-8"))
    problems = diff(fetch_contracts(lock), read_local(DEST))
    if problems:
        print(f"contracts/ が qata の {lock.commit} と違う:", file=sys.stderr)
        for line in problems:
            print(f"  {line}", file=sys.stderr)
        print(
            "写し直すには: uv run python scripts/contracts.py sync <commit>",
            file=sys.stderr,
        )
        return 1
    print(f"contracts/ は qata の {lock.commit} と同じ")
    return 0


def sync(commit: str, repository: str) -> int:
    lock = Lock(repository=repository, commit=commit)
    lock = parse_lock(format_lock(lock))  # SHA の形を確かめる
    write_local(DEST, fetch_contracts(lock))
    LOCK_PATH.write_text(format_lock(lock), encoding="utf-8", newline="\n")
    print(f"contracts/ を qata の {lock.commit} から写した")
    return 0


def main(argv: list[str] | None = None) -> int:
    # Windows のコンソールの文字コードでは日本語を書き出せないことがある
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="qata の contracts/ の写しを作り直す・確かめる"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="写しが contracts.lock の版と同じか確かめる")
    p_sync = sub.add_parser("sync", help="qata の指定のコミットから写し直す")
    p_sync.add_argument("commit", help="qata のコミットの完全な SHA")
    p_sync.add_argument("--repository", default=DEFAULT_REPOSITORY)
    args = parser.parse_args(argv)
    if args.command == "check":
        return check()
    return sync(args.commit, args.repository)


if __name__ == "__main__":
    sys.exit(main())
