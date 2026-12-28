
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
from PySide6.QtCore import Signal, Qt
from pathlib import Path


class HistoryPage(QWidget):

    refresh_requested = Signal()
    operation_selected = Signal(str)
    rollback_requested = Signal(str)

    def __init__(self):
        super().__init__()

        self.operations = {}
        self.create_ui()

    def create_ui(self):

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 15, 0, 0)
        layout.setSpacing(15)

        # Header

        header = QHBoxLayout()

        title = QLabel("İşlem Geçmişi")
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
            "Dosya organizasyon operasyonlarını ve geri alma durumlarını burada görebilirsin."
        )
        description.setObjectName("description")

        layout.addWidget(description)

        # Operations table

        self.history_table = QTableWidget()
        self.history_table.setColumnCount(8)

        self.history_table.setHorizontalHeaderLabels([
            "İşlem Tarihi",
            "Dosyalar",
            "Durum",
            "Başarılı",
            "Başarısız",
            "Atlanan",
            "Geri Alınan",
            "İşlem"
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
            2, QHeaderView.ResizeMode.ResizeToContents
        )

        for column in range(3, 7):
            table_header.setSectionResizeMode(
                column,
                QHeaderView.ResizeMode.Fixed
            )

        # Sayaç sütunları

        for column in range(3, 7):
            table_header.setSectionResizeMode(
                column,
                QHeaderView.ResizeMode.Fixed
            )
            self.history_table.setColumnWidth(column, 90)

        # İşlem sütunu

        table_header.setSectionResizeMode(
            7,
            QHeaderView.ResizeMode.Fixed
        )
        self.history_table.setColumnWidth(7, 110)

        self.history_table.verticalHeader().setVisible(False)

        self.history_table.cellDoubleClicked.connect(
            self._on_operation_double_clicked
        )

        layout.addWidget(self.history_table)

        # Operation details panel

        self.details_panel = QWidget()
        self.details_panel.setObjectName("details_panel")

        details_layout = QVBoxLayout(self.details_panel)
        details_layout.setContentsMargins(10, 10, 10, 10)
        details_layout.setSpacing(10)

        details_header = QHBoxLayout()

        self.details_title = QLabel("Operasyon Ayrıntıları")
        self.details_title.setObjectName("section_title")

        close_button = QPushButton("Kapat")
        close_button.setObjectName("secondary_button")
        close_button.clicked.connect(
            self.details_panel.hide
        )

        details_header.addWidget(self.details_title)
        details_header.addStretch()
        details_header.addWidget(close_button)

        details_layout.addLayout(details_header)

        self.details_table = QTableWidget()
        self.details_table.setColumnCount(5)

        self.details_table.setHorizontalHeaderLabels([
            "Dosya Adı",
            "Kaynak",
            "Hedef",
            "Durum",
            "Açıklama"
        ])

        self.details_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.details_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.details_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        details_table_header = self.details_table.horizontalHeader()

        details_table_header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        details_table_header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        details_table_header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        details_table_header.setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        details_table_header.setSectionResizeMode(
            4, QHeaderView.ResizeMode.ResizeToContents
        )

        self.details_table.verticalHeader().setVisible(False)

        details_layout.addWidget(self.details_table)

        self.details_panel.hide()

        layout.addWidget(self.details_panel)

    def display_operations(self, operations: list[dict]):

        self.operations = {
            operation["operation_id"]: operation
            for operation in operations
        }

        self.history_table.setRowCount(0)
        self.details_panel.hide()

        for operation in operations:

            row = self.history_table.rowCount()
            self.history_table.insertRow(row)

            timestamp = operation.get("timestamp", "")
            timestamp = timestamp.replace("T", " ")
            timestamp = timestamp.replace("+00:00", " UTC")

            status = operation.get("status", "unknown")

            file_names = [
                Path(file.get("source_path") or "").name
                for file in operation.get("files", [])
                if file.get("source_path")
            ]

            visible_names = file_names[:2]

            files_text = ", ".join(visible_names)

            if len(file_names) > 2:
                files_text += f" (+{len(file_names) - 2})"

            if not files_text:
                files_text = "—"

            status_labels = {
                "completed": "Tamamlandı",
                "completed_with_errors": "Hatalı tamamlandı",
                "failed": "Başarısız",
                "running": "Devam ediyor"
            }

            values = [
                timestamp,
                files_text,
                status_labels.get(status, status),
                str(operation.get("successful_count", 0)),
                str(operation.get("failed_count", 0)),
                str(operation.get("skipped_count", 0)),
                str(operation.get("rolled_back_count", 0)),
                ""
            ]

            for column, value in enumerate(values):

                item = QTableWidgetItem(value)

                if column == 0:
                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        operation["operation_id"]
                    )

                # Tooltip kaldırıldı.
                self.history_table.setItem(row, column, item)


            rollback_available = operation.get(
                "rollback_available",
                False
            )

            rolled_back_count = operation.get(
                "rolled_back_count",
                0
            )

            if rollback_available:

                rollback_button = QPushButton("↶  Geri Al")
                rollback_button.setObjectName("rollback_button")

                rollback_button.clicked.connect(
                    lambda checked=False, operation_id=operation["operation_id"]:
                    self.rollback_requested.emit(operation_id)
                )

                self.history_table.setCellWidget(
                    row,
                    7,
                    rollback_button
                )

            else:

                if rolled_back_count > 0:
                    label_text = "Geri alındı"

                elif operation.get("protected_count", 0) > 0:
                    label_text = "Koruma altında"


                else:

                    label_text = "—"

                rollback_label = QLabel(label_text)
                rollback_label.setAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

                self.history_table.setCellWidget(
                    row,
                    7,
                    rollback_label
                )

        return self.history_table.rowCount()

    def _on_operation_double_clicked(self, row, column):

        item = self.history_table.item(row, 0)

        if item is None:
            return

        operation_id = item.data(Qt.ItemDataRole.UserRole)

        if not operation_id:
            return

        self.display_operation_details(operation_id)
        self.operation_selected.emit(operation_id)

    def display_operation_details(self, operation_id: str):

        operation = self.operations.get(operation_id)

        if operation is None:
            return

        self.details_title.setText(
            f"Operasyon Ayrıntıları - {operation_id[:8]}"
        )

        self.details_table.setRowCount(0)

        file_statuses = {
            "moved": "Taşındı",
            "failed": "Başarısız",
            "skipped": "Atlandı",
            "protected": "Koruma altında",
            "rolled_back": "Geri alındı"
        }

        for file in operation.get("files", []):

            row = self.details_table.rowCount()
            self.details_table.insertRow(row)

            source = file.get("source_path") or ""
            destination = file.get("destination_path") or ""

            file_name = source.replace("\\", "/").split("/")[-1]

            values = [
                file_name,
                source,
                destination,
                file_statuses.get(
                    file.get("status", ""),
                    file.get("status", "")
                ),
                file.get("reason", "")
            ]

            for column, value in enumerate(values):

                full_value = str(value)

                if column in (1, 2) and full_value:
                    path = Path(full_value)

                    if len(full_value) > 55:
                        display_value = (
                            f"...\\{path.parent.name}\\{path.name}"
                        )
                    else:
                        display_value = full_value

                    item = QTableWidgetItem(display_value)
                    item.setToolTip(full_value)

                else:
                    item = QTableWidgetItem(full_value)

                self.details_table.setItem(
                    row,
                    column,
                    item
                )

        self.details_panel.show()
