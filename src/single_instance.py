from __future__ import annotations

from typing import Callable, List

from PySide6.QtCore import QByteArray, QDataStream, QIODevice
from PySide6.QtNetwork import QLocalServer, QLocalSocket


def _encode_paths(paths: List[str]) -> bytes:
    ba = QByteArray()
    ds = QDataStream(ba, QIODevice.WriteOnly)
    ds.writeInt32(len(paths))
    for p in paths:
        ds.writeQString(p)
    return bytes(ba)


def _decode_paths(payload: bytes) -> List[str]:
    ba = QByteArray(payload)
    ds = QDataStream(ba, QIODevice.ReadOnly)
    n = ds.readInt32()
    out: List[str] = []
    for _ in range(max(0, n)):
        out.append(ds.readQString())
    return out


class SingleInstance:
    """
    Single-instance + IPC path passing using QLocalServer/QLocalSocket.
    """

    def __init__(self, server_name: str, on_paths: Callable[[List[str]], None]) -> None:
        self.server_name = server_name
        self.on_paths = on_paths
        self.server: QLocalServer | None = None

    def try_send_to_existing(self, paths: List[str], timeout_ms: int = 300) -> bool:
        sock = QLocalSocket()
        sock.connectToServer(self.server_name)
        if not sock.waitForConnected(timeout_ms):
            return False
        payload = _encode_paths(paths)
        sock.write(payload)
        sock.flush()
        sock.waitForBytesWritten(timeout_ms)
        sock.disconnectFromServer()
        return True

    def start_server(self) -> bool:
        # Cleanup stale server if any
        QLocalServer.removeServer(self.server_name)
        srv = QLocalServer()
        if not srv.listen(self.server_name):
            return False
        srv.newConnection.connect(self._handle_new_connection)
        self.server = srv
        return True

    def _handle_new_connection(self) -> None:
        assert self.server is not None
        sock = self.server.nextPendingConnection()
        if sock is None:
            return

        if not sock.waitForReadyRead(500):
            sock.disconnectFromServer()
            return

        payload = bytes(sock.readAll())
        sock.disconnectFromServer()
        try:
            paths = _decode_paths(payload)
            if paths:
                self.on_paths(paths)
        except Exception:
            pass