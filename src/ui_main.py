from __future__ import annotations

import os
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from settings import AppSettings
from settings_dialog import SettingsDialog
from processor import ProcessRequest, process_one, is_supported


COL_NAME = 0
COL_FORMAT = 1
COL_WIDTH = 2
COL_OUTFMT = 3
COL_OVERWRITE = 4
COL_ORIGSIZE = 5
COL_NEWSIZE = 6
COL_RESULT = 7

HEADERS = [
    "ファイル名",
    "形式",
    "横幅(px)",
    "出力形式",
    "上書き",
    "元サイズ",
    "新サイズ",
    "結果",
]


class MainWindow(QMainWindow):
    def __init__(self, settings: AppSettings) -> None:
        super().__init__()
        self.settings = settings
        self.setWindowTitle("ImageTool")

        self._build_ui()
        self.setAcceptDrops(True)

        # 起動時のウィンドウサイズ（表が見える程度に）
        self.resize(1100, 650)
        self.setMinimumSize(980, 520)

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)

        self.table = QTableWidget(0, len(HEADERS))
        self.table.setHorizontalHeaderLabels(HEADERS)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.DoubleClicked | QTableWidget.EditKeyPressed)

        # 表の見やすさ改善
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setStretchLastSection(True)

        self.progress = QLabel("")
        self.done = QLabel("")
        self.done.setVisible(False)

        self.btn_start = QPushButton("スタート")
        self.btn_start.clicked.connect(self.on_start)

        layout = QVBoxLayout()
        layout.addWidget(self.table)

        bottom = QHBoxLayout()
        bottom.addWidget(self.progress, 1)
        bottom.addWidget(self.done, 0, Qt.AlignRight)
        bottom.addWidget(self.btn_start, 0)
        layout.addLayout(bottom)

        root.setLayout(layout)

        # --- Menu ---
        clear_action = QAction("一覧をクリア", self)
        clear_action.triggered.connect(self.clear_table)

        settings_action = QAction("設定", self)
        settings_action.setShortcut(QKeySequence("Ctrl+,"))
        settings_action.triggered.connect(self.open_settings)

        menubar = self.menuBar()
        menu = menubar.addMenu("メニュー")
        menu.addAction(settings_action)
        menu.addSeparator()
        menu.addAction(clear_action)

    # --- Drag & Drop (window) ---
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        paths = [u.toLocalFile() for u in urls]
        self.add_paths(paths)

    # --- public hook for single-instance receiver ---
    def add_paths(self, paths: List[str]) -> None:
        added = 0
        for p in paths:
            if not p:
                continue
            if os.path.isdir(p):
                continue
            if not is_supported(p):
                continue
            self._add_one(p)
            added += 1
        if added:
            self.done.setVisible(False)

    def clear_table(self) -> None:
        self.table.setRowCount(0)
        self.progress.setText("")
        self.done.setVisible(False)

    def open_settings(self) -> None:
        dlg = SettingsDialog(self.settings, self)
        if dlg.exec() == dlg.Accepted:
            self.refresh_width_presets_in_table()

    def refresh_width_presets_in_table(self) -> None:
        """
        設定画面で更新した「よく使う横幅」を、一覧内の横幅コンボボックスに反映する。
        - 全行更新
        - 現在の入力値（数値のみ表示）は保持
        """
        presets = self.settings.width_presets()
        for row in range(self.table.rowCount()):
            w = self.table.cellWidget(row, COL_WIDTH)
            if not isinstance(w, QComboBox):
                continue

            # 現在の表示値（数値のみ）を保持
            current_text = w.currentText().strip()
            digits = "".join(ch for ch in current_text if ch.isdigit())
            keep_text = digits if digits else current_text

            self._fill_width_combo_items(w, presets)
            w.setEditText(keep_text)

        self.table.resizeColumnsToContents()

    def _add_one(self, path: str) -> None:
        p = Path(path)
        row = self.table.rowCount()
        self.table.insertRow(row)

        # ファイル名
        item_name = QTableWidgetItem(p.name)
        item_name.setData(Qt.UserRole, str(p))
        item_name.setFlags(item_name.flags() ^ Qt.ItemIsEditable)
        self.table.setItem(row, COL_NAME, item_name)

        # 形式（表示のみ）
        fmt = p.suffix.lower()
        fmt_disp = "PNG" if fmt == ".png" else "JPEG"
        item_fmt = QTableWidgetItem(fmt_disp)
        item_fmt.setFlags(item_fmt.flags() ^ Qt.ItemIsEditable)
        self.table.setItem(row, COL_FORMAT, item_fmt)

        # 横幅コンボ（表示は数値のみ／候補に説明）
        width_combo = QComboBox()
        width_combo.setEditable(True)
        width_combo.setInsertPolicy(QComboBox.NoInsert)

        presets = self.settings.width_presets()
        self._fill_width_combo_items(width_combo, presets)

        current_w = self._probe_width(path) or 0
        # ★重要：項目追加後に setEditText しないと、先頭アイテムで上書きされることがある
        width_combo.setEditText(str(current_w) if current_w else "")

        self.table.setCellWidget(row, COL_WIDTH, width_combo)

        # 出力形式コンボ
        out_combo = QComboBox()
        out_combo.addItem("PNG")
        out_combo.addItem("JPEG")
        out_combo.setCurrentText(fmt_disp)
        self.table.setCellWidget(row, COL_OUTFMT, out_combo)

        # 上書き
        cb = QCheckBox()
        cb.setChecked(True)
        cb.setStyleSheet("margin-left: 12px;")
        self.table.setCellWidget(row, COL_OVERWRITE, cb)

        # 元サイズ
        try:
            size = os.path.getsize(path)
            item_os = QTableWidgetItem(_fmt_bytes(size))
        except Exception:
            item_os = QTableWidgetItem("-")
        item_os.setFlags(item_os.flags() ^ Qt.ItemIsEditable)
        self.table.setItem(row, COL_ORIGSIZE, item_os)

        # 新サイズ・結果
        item_ns = QTableWidgetItem("")
        item_ns.setFlags(item_ns.flags() ^ Qt.ItemIsEditable)
        self.table.setItem(row, COL_NEWSIZE, item_ns)

        item_res = QTableWidgetItem("")
        item_res.setFlags(item_res.flags() ^ Qt.ItemIsEditable)
        self.table.setItem(row, COL_RESULT, item_res)

        self.table.resizeColumnsToContents()

    def _fill_width_combo_items(self, combo: QComboBox, presets) -> None:
        """
        候補は「720px（説明）」のように表示。
        ただし選択後の表示は数値のみ（"720"）に戻す。
        """
        combo.blockSignals(True)
        combo.clear()

        for preset in presets:
            label = f"{preset.width}px"
            if preset.label:
                label += f"（{preset.label}）"
            combo.addItem(label, preset.width)

        combo.blockSignals(False)

        # 既に接続済みだと多重接続になるので、一旦外すのはQt的に難しい。
        # 代わりに「接続済みフラグ」を持つ。
        if not combo.property("_imagetool_width_connected"):
            combo.setProperty("_imagetool_width_connected", True)

            def _on_index_changed(idx: int) -> None:
                if idx < 0:
                    return
                w = combo.itemData(idx)
                if isinstance(w, int) and w > 0:
                    # 表の表示は数値だけに戻す
                    combo.setEditText(str(w))

            combo.currentIndexChanged.connect(_on_index_changed)

    def _probe_width(self, path: str) -> Optional[int]:
        try:
            from PIL import Image
            with Image.open(path) as im:
                return int(im.size[0])
        except Exception:
            return None

    def _row_request(self, row: int) -> Optional[ProcessRequest]:
        item_name = self.table.item(row, COL_NAME)
        if item_name is None:
            return None
        path = item_name.data(Qt.UserRole)
        if not path:
            return None

        width_widget = self.table.cellWidget(row, COL_WIDTH)
        out_widget = self.table.cellWidget(row, COL_OUTFMT)
        ow_widget = self.table.cellWidget(row, COL_OVERWRITE)

        target_width = 0
        if isinstance(width_widget, QComboBox):
            text = width_widget.currentText().strip()
            digits = "".join(ch for ch in text if ch.isdigit())
            if digits:
                target_width = int(digits)

        out_fmt = "PNG"
        if isinstance(out_widget, QComboBox):
            out_fmt = out_widget.currentText().strip().upper()
            if out_fmt not in ("PNG", "JPEG"):
                out_fmt = "PNG"

        overwrite = True
        if isinstance(ow_widget, QCheckBox):
            overwrite = ow_widget.isChecked()

        return ProcessRequest(
            path=str(path),
            target_width=int(target_width),
            output_format=out_fmt,
            overwrite=bool(overwrite),
            jpeg_quality=self.settings.jpeg_quality(),
        )

    def on_start(self) -> None:
        n = self.table.rowCount()
        if n == 0:
            return

        if self.settings.should_warn_overwrite():
            if not self._confirm_overwrite():
                return

        self.btn_start.setEnabled(False)
        self.done.setVisible(False)

        for i in range(n):
            self.progress.setText(f"{i+1} / {n} 枚処理済み")
            QApplication.processEvents()

            req = self._row_request(i)
            if not req:
                self._set_row_result(i, ok=False, msg="invalid row", new_size=None)
                continue

            res = process_one(req)
            self._set_row_result(i, ok=res.ok, msg=res.message, new_size=res.new_size)

        self.progress.setText("")
        self.done.setText("☑ すべての処理が終わりました")
        self.done.setVisible(True)
        self.btn_start.setEnabled(True)

    def _confirm_overwrite(self) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("確認")
        box.setText("上書き保存します。元の画像は置き換えられます。続行しますか？")
        cb = QCheckBox("次回から表示しない")
        box.setCheckBox(cb)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        ret = box.exec()
        if cb.isChecked():
            self.settings.set_warn_overwrite(False)
        return ret == QMessageBox.Yes

    def _set_row_result(self, row: int, ok: bool, msg: str, new_size: Optional[int]) -> None:
        item_ns = self.table.item(row, COL_NEWSIZE)
        item_res = self.table.item(row, COL_RESULT)
        if item_ns:
            item_ns.setText(_fmt_bytes(new_size) if (new_size is not None and ok) else ("-" if not ok else ""))
        if item_res:
            item_res.setText("成功" if ok else (f"失敗: {msg}" if msg else "失敗"))


def _fmt_bytes(n: Optional[int]) -> str:
    if n is None:
        return "-"
    n = int(n)
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n/1024:.1f} KB"
    return f"{n/(1024*1024):.2f} MB"