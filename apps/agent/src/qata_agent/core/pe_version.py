"""実行ファイル（PE）のバージョンのリソースから、数値の版（固定の 4 つの数）を読む。

開いたハンドルから読むための部品。パスで開き直す OS の関数は、書き込みの共有を許さず
に開くので使わない。docs/design/file.md の INFO-SEQ-01、INFO-SEQ-06。
"""

from __future__ import annotations

import struct
from collections.abc import Callable

ReadAt = Callable[[int, int], bytes]  # （位置, バイト数）→ 読めた分のバイト列
ToOffset = Callable[[int], int]

_RT_VERSION = 16
_FIXED_SIGNATURE = b"\xbd\x04\xef\xfe"  # 0xFEEF04BD（リトルエンディアン）
_MAX_ENTRIES = 1024
_MAX_VERSION_BYTES = 4096
_MIN_DIRECTORIES = 3  # リソースは 3 番目のデータディレクトリ


def _u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def _u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def fixed_version(read_at: ReadAt) -> str | None:
    """ "a.b.c.d" を返す。PE でない・リソースがない・壊れているなら None。"""
    try:
        return _fixed_version(read_at)
    except (struct.error, IndexError, ValueError):
        return None


def _resource_directory(read_at: ReadAt) -> tuple[int, ToOffset] | None:
    """リソースのディレクトリのファイル内の位置と、RVA→位置の変換。なければ None。"""
    dos = read_at(0, 64)
    if dos[:2] != b"MZ":
        return None
    pe = _u32(dos, 60)
    header = read_at(pe, 24)
    if header[:4] != b"PE\0\0":
        return None
    section_count = _u16(header, 6)
    optional_size = _u16(header, 20)
    optional = read_at(pe + 24, optional_size)
    directories = {0x10B: 96, 0x20B: 112}.get(_u16(optional, 0))
    if directories is None or _u32(optional, directories - 4) < _MIN_DIRECTORIES:
        return None
    resource_rva = _u32(optional, directories + 16)
    if resource_rva == 0:
        return None
    sections = read_at(pe + 24 + optional_size, section_count * 40)

    def to_offset(rva: int) -> int:
        for i in range(section_count):
            s = sections[i * 40 : (i + 1) * 40]
            virtual, raw_size = _u32(s, 8), _u32(s, 16)
            address, raw = _u32(s, 12), _u32(s, 20)
            if address <= rva < address + max(virtual, raw_size):
                return rva - address + raw
        raise ValueError("RVA が節にない")

    return to_offset(resource_rva), to_offset


def _first_child(read_at: ReadAt, directory: int, wanted: int | None) -> int:
    head = read_at(directory, 16)
    count = min(_u16(head, 12) + _u16(head, 14), _MAX_ENTRIES)
    table = read_at(directory + 16, count * 8)
    for i in range(count):
        if wanted is None or _u32(table, i * 8) == wanted:
            return _u32(table, i * 8 + 4)
    raise ValueError("エントリがない")


def _fixed_version(read_at: ReadAt) -> str | None:
    found = _resource_directory(read_at)
    if found is None:
        return None
    base, to_offset = found
    type_target = _first_child(read_at, base, _RT_VERSION)
    name_target = _first_child(read_at, base + (type_target & 0x7FFFFFFF), None)
    language_target = _first_child(read_at, base + (name_target & 0x7FFFFFFF), None)
    data_entry = read_at(base + language_target, 16)
    rva, size = _u32(data_entry, 0), _u32(data_entry, 4)
    data = read_at(to_offset(rva), min(size, _MAX_VERSION_BYTES))
    at = data.find(_FIXED_SIGNATURE)
    if at < 0:
        return None
    ms, ls = _u32(data, at + 8), _u32(data, at + 12)
    return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
