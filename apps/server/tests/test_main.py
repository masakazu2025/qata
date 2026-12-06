import socket
import threading
import time

import pytest
import uvicorn

from qata_server.__main__ import build_config, main
from qata_server.settings import HOST, Settings


def free_port() -> int:
    with socket.socket() as s:
        s.bind((HOST, 0))
        return int(s.getsockname()[1])


def test_STA_RULE_02_ポートが使用中なら終了コード_3_で終わる() -> None:
    """STA-RULE-02"""
    with socket.socket() as busy:
        busy.bind((HOST, 0))
        busy.listen()
        port = int(busy.getsockname()[1])
        with pytest.raises(SystemExit) as caught:
            main(["--port", str(port)])
    assert caught.value.code == 3


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(["--port", "0"], id="ポートの範囲の外"),
        pytest.param(["--agent-url", "ftp://h"], id="--agent-url の誤り"),
    ],
)
def test_STA_RULE_03_引数の誤りは終了コード_2_で終わり値を表示しない(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """STA-RULE-03"""
    with pytest.raises(SystemExit) as caught:
        main(argv)
    assert caught.value.code == 2
    assert "ftp://h" not in capsys.readouterr().err


def test_STA_RULE_01_127_0_0_1_だけを待ち受け_qata_agent_へつなぎに行かない() -> None:
    """STA-RULE-01"""
    # 呼ぶ先は、何も待ち受けていないポート。起動が呼びに行けば、接続の失敗が出る
    settings = Settings(port=free_port(), agent_url=f"http://{HOST}:{free_port()}")
    server = uvicorn.Server(build_config(settings))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        assert server.started
        [listening] = [
            sock.getsockname()
            for srv in server.servers
            for sock in srv.sockets  # type: ignore[union-attr]  # asyncio の型が sockets を Optional にしている
        ]
        assert listening[0] == HOST
        with socket.create_connection((HOST, settings.port), timeout=2):
            pass
    finally:
        server.should_exit = True
        thread.join(timeout=5)
