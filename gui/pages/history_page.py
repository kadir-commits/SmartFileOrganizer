
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QAbstractItemView,
    QHeaderView
)

from pathlib import PureWindowsPath


class HistoryPage(QWidget):

    refresh_requested = Signal()

    def __init__(self):
        super().__init__()

        self.create_ui()

    def create_ui(self):

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 15, 0, 0)
        layout.setSpacing(15)

        # Page header

        header = QHBoxLayout()

        title = QLabel("Dosya İşlem Geçmişi")
        title.setObjectName("section_title")

        refresh_button = QPushButton("Yenile")
        refresh_button.setObjectName("secondary_button")
        refresh_button.clicked.connect(
            self.refresh_requested.emit
        )

        header.addWidget(title)
        header.addStretch()
        header.addWidget(refresh_button)

        layout.addLayout(header)

        description = QLabel(
            "Dosyaların taşınma ve geri alma işlemlerini burada görebilirsin."
        )
        description.setObjectName("description")

        layout.addWidget(description)

        # History table

        self.history_table = QTableWidget()

        self.history_table.setColumnCount(5)
        self.history_table.setHorizontalHeaderLabels([
            "Dosya Adı",
            "Kaynak",
            "Hedef",
            "Tarih",
            "Durum"
        ])

        self.history_table.setAlternatingRowColors(True)
        self.history_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.history_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.history_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        table_header = self.history_table.horizontalHeader()

        table_header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        table_header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        table_header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        table_header.setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        table_header.setSectionResizeMode(
            4, QHeaderView.ResizeMode.ResizeToContents
        )

        self.history_table.verticalHeader().setVisible(False)

        layout.addWidget(self.history_table)

    def display_records(self, records: list[dict]):

        self.history_table.setRowCount(0)

        event_statuses = {
            "file_move_completed": "Taşındı",
            "file_move_failed": "Başarısız",
            "file_move_skipped": "Atlandı",
            "file_move_rolled_back": "Geri alındı"
        }

        for record in records:

            event = record.get("event")

            if event not in event_statuses:
                continue

            source = record.get("source_path", "")
            destination = record.get("destination_path", "")

            file_path = source or destination
            file_name = PureWindowsPath(file_path).name

            timestamp = record.get("timestamp", "")
            timestamp = timestamp.replace("T", " ")
            timestamp = timestamp.replace("+00:00", " UTC")

            status = event_statuses[event]

            row = self.history_table.rowCount()
            self.history_table.insertRow(row)

            values = [
                file_name,
                source,
                destination,
                timestamp,
                status
            ]

            for column, value in enumerate(values):

                item = QTableWidgetItem(str(value))
                item.setToolTip(str(value))

                self.history_table.setItem(
                    row,
                    column,
                    item
                )

        return self.history_table.rowCount()
