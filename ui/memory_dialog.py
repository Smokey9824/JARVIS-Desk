"""Inspect/delete durable memories without contacting an AI provider."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QHBoxLayout,
                               QLabel, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)
from ..memory import MemoryStore


class MemoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("JARVIS — Long-term memory")
        self.resize(780, 460)
        self.store = MemoryStore()
        layout = QVBoxLayout(self)
        info = QLabel("Stored locally, across app restarts. Deleting a task marks it complete. "
                      "Deleting memory does not clear the current chat; use CLEAR as well if needed.")
        info.setWordWrap(True)
        layout.addWidget(info)
        self.category = QComboBox()
        self.category.addItem("All categories", None)
        for key in ("fact", "preference", "idea", "task"):
            self.category.addItem(key.title(), key)
        layout.addWidget(self.category)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["ID", "Category", "Memory"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        row = QHBoxLayout()
        refresh = QPushButton("Refresh")
        delete = QPushButton("Delete selected / complete task")
        clear = QPushButton("Delete all memories")
        close = QPushButton("Close")
        for button in (refresh, delete, clear, close):
            row.addWidget(button)
        layout.addLayout(row)
        self.status = QLabel("")
        layout.addWidget(self.status)
        refresh.clicked.connect(self.refresh)
        self.category.currentIndexChanged.connect(self.refresh)
        delete.clicked.connect(self.delete_selected)
        clear.clicked.connect(self.clear_all)
        close.clicked.connect(self.accept)
        self.refresh()

    def refresh(self):
        try:
            memories = self.store.list(category=self.category.currentData(), limit=100)
            self.table.setRowCount(len(memories))
            for row, item in enumerate(memories):
                for col, key in enumerate(("id", "category", "text")):
                    cell = QTableWidgetItem(str(item[key]))
                    cell.setData(Qt.UserRole, item["id"])
                    self.table.setItem(row, col, cell)
            self.status.setText(f"Showing {len(memories)} most recent memories (maximum 100 per view).")
        except Exception:
            self.status.setText("Could not read memory storage. Check access to the JARVIS user folder.")

    def delete_selected(self):
        row = self.table.currentRow()
        if row < 0:
            return
        memory_id = self.table.item(row, 0).data(Qt.UserRole)
        try:
            self.store.delete(memory_id)
            self.refresh()
        except Exception:
            self.status.setText("Could not delete this memory.")

    def clear_all(self):
        if QMessageBox.question(self, "Delete all memories?", "Permanently delete all long-term memories?",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            self.store.clear()
            self.refresh()
        except Exception:
            self.status.setText("Could not clear memory storage.")
