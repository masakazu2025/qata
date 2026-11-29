"""qata-agent の場所の確かめ。

図や表は docs/design/startup.md（BOOT-RANGE・BOOT-MSG）。
"""

from __future__ import annotations

import pytest

from qata_server.agent import normalize_agent_url

# ---- BOOT-RANGE：場所の確かめ ----


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        pytest.param(
            "http://127.0.0.1:8000", "http://127.0.0.1:8000", id="BOOT-RANGE-03"
        ),
        pytest.param(
            "HTTPS://agent.example", "HTTPS://agent.example", id="BOOT-RANGE-03-upper"
        ),
        pytest.param("http://[::1]:8000", "http://[::1]:8000", id="BOOT-RANGE-04-ipv6"),
        pytest.param("http://h:1", "http://h:1", id="BOOT-RANGE-05-low"),
        pytest.param("http://h:65535", "http://h:65535", id="BOOT-RANGE-05-high"),
        pytest.param("http://h:", "http://h:", id="BOOT-RANGE-05-empty"),
        pytest.param(
            "http://127.0.0.1:8000/", "http://127.0.0.1:8000", id="BOOT-RANGE-06"
        ),
        pytest.param(
            "https://agent.example/qata/",
            "https://agent.example/qata",
            id="BOOT-RANGE-06-path",
        ),
        pytest.param("  http://h:8000  ", "http://h:8000", id="BOOT-RANGE-09"),
    ],
)
def test_normalize_agent_url(url: str, expected: str):
    """BOOT-RANGE-03、BOOT-RANGE-04、BOOT-RANGE-05、BOOT-RANGE-06、BOOT-RANGE-09：受け付ける場所と、整えたあとの形。"""
    assert normalize_agent_url(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        pytest.param("", id="BOOT-RANGE-03-empty"),
        pytest.param("127.0.0.1:8000", id="BOOT-RANGE-03-no-scheme"),
        pytest.param("ftp://127.0.0.1", id="BOOT-RANGE-03-ftp"),
        pytest.param("http://", id="BOOT-RANGE-04"),
        pytest.param("http://127.0.0.1:abc", id="BOOT-RANGE-05-abc"),
        pytest.param("http://127.0.0.1:0", id="BOOT-RANGE-05-0"),
        pytest.param("http://127.0.0.1:99999", id="BOOT-RANGE-05-99999"),
        pytest.param("http://[::1", id="BOOT-RANGE-04-broken"),
        pytest.param("http://h/?a=1", id="BOOT-RANGE-08-query"),
        pytest.param("http://h/#x", id="BOOT-RANGE-08-fragment"),
        pytest.param("http://a b/", id="BOOT-RANGE-09"),
        pytest.param("http://h/a@b", id="BOOT-RANGE-06-at"),
        pytest.param("http://user:secret@h", id="BOOT-RANGE-07"),
        pytest.param("http://user@h", id="BOOT-RANGE-07-user"),
    ],
)
def test_normalize_agent_url_rejects(url: str):
    """BOOT-RANGE-03、BOOT-RANGE-04、BOOT-RANGE-05、BOOT-RANGE-06、BOOT-RANGE-07、BOOT-RANGE-08、BOOT-RANGE-09：受け付けない場所。"""
    with pytest.raises(ValueError, match=r"^qata-agent の場所"):
        normalize_agent_url(url)


Q = "qata-agent の場所に ? や # は付けない"
AT = "qata-agent の場所に、ユーザー名やパスワード（…@）は付けない"
BOTH = "qata-agent の場所に、ユーザー名やパスワード（…@）や、? や # は付けない"
UNREADABLE = (
    "qata-agent の場所を URL として読めない（ポートは数字、IPv6 は [ ] で囲む）"
)
SCHEME = (
    "qata-agent の場所は、http:// か https:// で始まり、名前（ホスト）のある URL にする"
)
PORT = "qata-agent の場所のポートは 1〜65535 にする"
SPACE = "qata-agent の場所に空白は入れない"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        pytest.param("http://h/?token=secret", Q, id="BOOT-MSG-01"),
        pytest.param("http://h/#secret", Q, id="BOOT-MSG-01-fragment"),
        pytest.param("http://h:abc/?token=secret", Q, id="BOOT-MSG-01-port"),
        pytest.param("http://user:secret@127.0.0.1:8000", AT, id="BOOT-MSG-02"),
        pytest.param("http://user@127.0.0.1:8000", AT, id="BOOT-MSG-02-user"),
        pytest.param("http://h/a@b", AT, id="BOOT-MSG-02-path"),
        pytest.param("user:pw@h/x://y", AT, id="BOOT-MSG-02-no-scheme"),
        pytest.param("u:pw@h:8000/a://b@c", AT, id="BOOT-MSG-02-later-scheme"),
        pytest.param("user://secret@h:8000", AT, id="BOOT-MSG-02-slashes"),
        pytest.param("http://us/er:p://w@h:8000", AT, id="BOOT-MSG-02-slash"),
        pytest.param("http://user:secret@127.0.0.1:abc", AT, id="BOOT-MSG-02-port"),
        pytest.param("ftp://user:secret@127.0.0.1", AT, id="BOOT-MSG-02-scheme"),
        pytest.param("http://user:secret@", AT, id="BOOT-MSG-02-no-host"),
        pytest.param("http://u:p@ss@h:8000", AT, id="BOOT-MSG-02-at-in-password"),
        pytest.param("http://user:pa#ss@127.0.0.1:8000", BOTH, id="BOOT-MSG-03"),
        pytest.param("http://user:pa?ss@127.0.0.1:8000", BOTH, id="BOOT-MSG-03-query"),
        pytest.param(
            "http://127.0.0.1:8000/?token=abc@SECRETTAIL", BOTH, id="BOOT-MSG-03-tail"
        ),
        pytest.param(
            "http://127.0.0.1:8000/#k=v@SECRETTAIL", BOTH, id="BOOT-MSG-03-hash-tail"
        ),
        pytest.param("http://u:p@h/?q=a@b", BOTH, id="BOOT-MSG-03-both"),
        pytest.param("http://127.0.0.1:abc", UNREADABLE, id="BOOT-MSG-08"),
        pytest.param("http://[::1", UNREADABLE, id="BOOT-MSG-04"),
        pytest.param("ftp://[::1", UNREADABLE, id="BOOT-MSG-04-ftp"),
        pytest.param("ftp://127.0.0.1", SCHEME, id="BOOT-MSG-05"),
        pytest.param("127.0.0.1:8000", SCHEME, id="BOOT-MSG-05-no-scheme"),
        pytest.param("http://", SCHEME, id="BOOT-MSG-05-no-host"),
        pytest.param("", SCHEME, id="BOOT-MSG-05-empty"),
        pytest.param("ftp://h:99999", SCHEME, id="BOOT-MSG-05-port-range"),
        pytest.param("ftp://h:abc", SCHEME, id="BOOT-MSG-05-port-text"),
        pytest.param("http://127.0.0.1:0", PORT, id="BOOT-MSG-06"),
        pytest.param("http://127.0.0.1:99999", PORT, id="BOOT-MSG-06-high"),
        pytest.param("http://a b/", SPACE, id="BOOT-MSG-07"),
    ],
)
def test_agent_url_error_message(url: str, expected: str):
    """BOOT-MSG（番号はパラメータの id）、BOOT-CAUSE-05、BOOT-CAUSE-06

    誤りの文は、何が誤りかだけ。入れた URL は一部も出さない。
    """
    with pytest.raises(ValueError, match=r"^qata-agent の場所") as info:
        normalize_agent_url(url)
    assert str(info.value) == expected
