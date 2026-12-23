"""Server Panggung harus bisa dihentikan walau browser masih menyambung ke aliran kejadian (/events tidak pernah selesai)."""

import socket
import threading
import time

import httpx
import uvicorn

from dalang.panggung import server


def port_kosong() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_berhenti_walau_browser_masih_tersambung(tmp_path):
    port = port_kosong()
    app = server.create_app(root=tmp_path, events_file=tmp_path / "events.jsonl")
    uv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, **server.SETELAN_UVICORN))
    benang = threading.Thread(target=uv.run, daemon=True)
    benang.start()
    batas = time.monotonic() + 10
    while not uv.started and time.monotonic() < batas:
        time.sleep(0.05)
    with httpx.Client(timeout=15) as c, c.stream("GET", f"http://127.0.0.1:{port}/events") as r:
        assert r.status_code == 200
        uv.should_exit = True                       # sama dengan Ctrl+C
        benang.join(timeout=8)
        assert not benang.is_alive(), "server masih menggantung menunggu aliran /events"
