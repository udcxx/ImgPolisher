from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from settings import AppSettings, PresetWidth


class SettingsDialog(QDialog):
    """
    設定画面：
    - よく使う横幅プリセット（説明<=50文字、サイズ=整数）を追加/編集/削除
    """

    COL_WIDTH = 0
    COL_LABEL = 1

    def __init__(self, settings: AppSettings, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("設定")
        self.setModal(True)

        self._build_ui()
        self._load()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        hint = QLabel("よく使う横幅サイズを追加・編集・削除できます。")
        layout.addWidget(hint)

        self.table = QTableWidget(0, 2, self)
        self.table.setHorizontalHeaderLabels(["サイズ(px)", "説明（50文字以内）"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.table, 1)

        # Editor row
        editor_row = QHBoxLayout()
        editor_row.addWidget(QLabel("サイズ"))
        self.spin_width = QSpinBox()
        self.spin_width.setRange(1, 99999)
        self.spin_width.setValue(1200)
        editor_row.addWidget(self.spin_width)

        editor_row.addWidget(QLabel("説明"))
        self.edit_label = QLineEdit()
        self.edit_label.setMaxLength(50)
        self.edit_label.setPlaceholderText("例：Web標準")
        editor_row.addWidget(self.edit_label, 1)

        self.btn_add = QPushButton("追加")
        self.btn_update = QPushButton("更新")
        self.btn_delete = QPushButton("削除")
        editor_row.addWidget(self.btn_add)
        editor_row.addWidget(self.btn_update)
        editor_row.addWidget(self.btn_delete)
        layout.addLayout(editor_row)

        self.btn_add.clicked.connect(self.on_add)
        self.btn_update.clicked.connect(self.on_update)
        self.btn_delete.clicked.connect(self.on_delete)

        # Buttons
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, parent=self)
        self.buttons.accepted.connect(self.on_ok)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        # Selection behavior
        self.table.itemSelectionChanged.connect(self._sync_editor_from_selection)

        # Convenience: Delete key
        delete_action = QAction(self)
        delete_action.setShortcut(Qt.Key_Delete)
        delete_action.triggered.connect(self.on_delete)
        self.addAction(delete_action)

        self._set_editor_enabled(False)

    def _load(self) -> None:
        presets = self.settings.width_presets()
        self.table.setRowCount(0)
        for p in presets:
            self._append_row(p.width, p.label)
        self.table.resizeColumnsToContents()

    def _append_row(self, width: int, label: str) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)

        item_w = QTableWidgetItem(str(int(width)))
        item_w.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        item_l = QTableWidgetItem(label or "")

        # non-editable; we edit via editor widgets
        item_w.setFlags(item_w.flags() ^ Qt.ItemIsEditable)
        item_l.setFlags(item_l.flags() ^ Qt.ItemIsEditable)

        self.table.setItem(row, self.COL_WIDTH, item_w)
        self.table.setItem(row, self.COL_LABEL, item_l)

    def _selected_row(self) -> int:
        rows = self.table.selectionModel().selectedRows()
        return rows[0].row() if rows else -1

    def _sync_editor_from_selection(self) -> None:
        row = self._selected_row()
        if row < 0:
            self._set_editor_enabled(False)
            return
        self._set_editor_enabled(True)

        w_item = self.table.item(row, self.COL_WIDTH)
        l_item = self.table.item(row, self.COL_LABEL)
        try:
            w = int(w_item.text()) if w_item else 0
        except Exception:
            w = 0
        self.spin_width.setValue(max(1, w))
        self.edit_label.setText(l_item.text() if l_item else "")

    def _set_editor_enabled(self, enabled: bool) -> None:
        self.btn_update.setEnabled(enabled)
        self.btn_delete.setEnabled(enabled)

    def _validate(self, width: int, label: str) -> Optional[str]:
        if width <= 0:
            return "サイズは1以上の整数にしてください。"
        if len(label) > 50:
            return "説明は50文字以内にしてください。"
        return None

    def _exists_width(self, width: int, exclude_row: int = -1) -> bool:
        for r in range(self.table.rowCount()):
            if r == exclude_row:
                continue
            try:
                w = int(self.table.item(r, self.COL_WIDTH).text())
            except Exception:
                continue
            if w == width:
                return True
        return False

    def on_add(self) -> None:
        width = int(self.spin_width.value())
        label = self.edit_label.text().strip()

        err = self._validate(width, label)
        if err:
            QMessageBox.warning(self, "入力エラー", err)
            return

        if self._exists_width(width):
            QMessageBox.warning(self, "入力エラー", f"{width}px は既に登録されています。")
            return

        self._append_row(width, label)
        self.table.resizeColumnsToContents()
        self._select_last()

    def _select_last(self) -> None:
        row = self.table.rowCount() - 1
        if row >= 0:
            self.table.selectRow(row)

    def on_update(self) -> None:
        row = self._selected_row()
        if row < 0:
            return

        width = int(self.spin_width.value())
        label = self.edit_label.text().strip()

        err = self._validate(width, label)
        if err:
            QMessageBox.warning(self, "入力エラー", err)
            return

        if self._exists_width(width, exclude_row=row):
            QMessageBox.warning(self, "入力エラー", f"{width}px は既に登録されています。")
            return

        self.table.item(row, self.COL_WIDTH).setText(str(width))
        self.table.item(row, self.COL_LABEL).setText(label)
        self.table.resizeColumnsToContents()

    def on_delete(self) -> None:
        row = self._selected_row()
        if row < 0:
            return
        self.table.removeRow(row)
        if self.table.rowCount() == 0:
            self.table.clearSelection()
            self._set_editor_enabled(False)
        else:
            self.table.selectRow(min(row, self.table.rowCount() - 1))

    def _gather_presets(self) -> List[PresetWidth]:
        presets: List[PresetWidth] = []
        for r in range(self.table.rowCount()):
            w_item = self.table.item(r, self.COL_WIDTH)
            l_item = self.table.item(r, self.COL_LABEL)
            if not w_item:
                continue
            try:
                w = int(w_item.text())
            except Exception:
                continue
            label = l_item.text().strip() if l_item else ""
            presets.append(PresetWidth(width=w, label=label))

        # sort by width asc
        presets.sort(key=lambda p: p.width)
        # de-dup by width (keep first)
        seen = set()
        out: List[PresetWidth] = []
        for p in presets:
            if p.width in seen:
                continue
            seen.add(p.width)
            out.append(p)
        return out

    def on_ok(self) -> None:
        presets = self._gather_presets()
        if not presets:
            ret = QMessageBox.question(
                self,
                "確認",
                "プリセットが0件です。このまま保存しますか？",
                QMessageBox.Yes | QMessageBox.No,
            )
            if ret != QMessageBox.Yes:
                return

        self.settings.set_width_presets(presets)
        self.accept()