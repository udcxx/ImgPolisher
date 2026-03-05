from __future__ import annotations

import sys
from typing import Callable, List, Optional

from PySide6.QtCore import QEvent
from PySide6.QtGui import QFileOpenEvent
from PySide6.QtWidgets import QApplication

from settings import AppSettings
from single_instance import SingleInstance
from ui_main import MainWindow


SERVER_NAME = "imagetool_single_instance_v01"


def _extract_paths_from_argv(argv: List[str]) -> List[str]:
    # argv[0] is exe/script
    return [a for a in argv[1:] if a and not a.startswith("-")]


class ImageToolApp(QApplication):
    """
    macOS: Dockにファイルをドロップして起動/追加した場合、
    argvではなく QFileOpenEvent で渡されることがある。
    それを拾ってウィンドウへ渡す。
    """

    def __init__(self, argv: List[str]) -> None:
        super().__init__(argv)
        self._file_open_handler: Optional[Callable[[List[str]], None]] = None
        self._pending_paths: List[str] = []

    def set_file_open_handler(self, handler: Callable[[List[str]], None]) -> None:
        self._file_open_handler = handler
        if self._pending_paths:
            paths = self._pending_paths[:]
            self._pending_paths.clear()
            self._file_open_handler(paths)

    def event(self, e) -> bool:
        # QFileOpenEvent: Finder/Dockからの「ファイルを開く」イベント
        if e.type() == QEvent.FileOpen and isinstance(e, QFileOpenEvent):
            path = e.file()
            if path:
                if self._file_open_handler is not None:
                    self._file_open_handler([path])
                else:
                    # ウィンドウがまだ出来ていない等、ハンドラ未設定の場合は保留
                    self._pending_paths.append(path)
            return True
        return super().event(e)


def main() -> int:
    app = ImageToolApp(sys.argv)
    settings = AppSettings()
    window = MainWindow(settings)

    def on_paths(paths: List[str]) -> None:
        window.add_paths(paths)
        window.show()
        window.raise_()
        window.activateWindow()

    # QFileOpenEvent の受け取り先を設定（mac Dock D&D 対応）
    app.set_file_open_handler(on_paths)

    instance = SingleInstance(SERVER_NAME, on_paths)

    # 通常の起動引数（WindowsショートカットD&Dなど）
    paths = _extract_paths_from_argv(sys.argv)

    # 既存インスタンスがいるなら、引数分だけ送って終了
    # （macのDock D&Dは QFileOpenEvent で届く場合があるので、
    #  ここではargv分のみ送る）
    if paths and instance.try_send_to_existing(paths):
        return 0

    # 自分がプライマリになる
    instance.start_server()

    window.show()
    if paths:
        window.add_paths(paths)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())