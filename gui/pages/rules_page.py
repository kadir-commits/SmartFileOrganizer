
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView
)

from gui.components.animated_switch import AnimatedSwitch


class RulesPage(QWidget):

    refresh_requested = Signal()
    add_rule_requested = Signal()
    delete_rule_requested = Signal(str)
    toggle_requested = Signal(str, bool)

    def __init__(self):
        super().__init__()

        self.create_ui()

    def create_ui(self):

        layout = QVBoxLayout(self)

        title = QLabel("Kural Yönetimi")
        title.setObjectName("section_title")

        description = QLabel(
            "Dosyaların için özel düzenleme kurallarını yönet."
        )
        description.setObjectName("description")

        # Header

        header_layout = QHBoxLayout()

        header_layout.addWidget(title)
        header_layout.addStretch()

        self.refresh_rules_button = QPushButton("Yenile")
        self.refresh_rules_button.setObjectName("secondary_button")
        self.refresh_rules_button.clicked.connect(
            self.refresh_requested.emit
        )

        self.add_rule_button = QPushButton("+ Yeni Kural")
        self.add_rule_button.setObjectName("primary_button")
        self.add_rule_button.clicked.connect(
            self.add_rule_requested.emit
        )

        header_layout.addWidget(self.add_rule_button)
        header_layout.addWidget(self.refresh_rules_button)

        layout.addLayout(header_layout)
        layout.addWidget(description)

        # Rules table

        self.rules_table = QTableWidget()

        self.rules_table.setColumnCount(6)

        self.rules_table.setHorizontalHeaderLabels([
            "Kural Adı",
            "Anahtar Kelimeler",
            "Hedef Klasör",
            "Öncelik",
            "Durum",
            "İşlemler"
        ])

        self.rules_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.rules_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.rules_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.rules_table.setAlternatingRowColors(True)

        layout.addWidget(self.rules_table)

    def display_rules(self, rules: list[dict]):

        self.rules_table.setRowCount(len(rules))

        for row, rule in enumerate(rules):

            enabled = rule["enabled"]

            values = [
                rule["name"],
                ", ".join(rule["keywords"]),
                rule["target_folder"],
                str(rule["priority"]),
                "Aktif" if enabled else "Devre dışı"
            ]

            for column, value in enumerate(values):

                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

                self.rules_table.setItem(
                    row,
                    column,
                    item
                )

            # Active / inactive switch

            toggle_switch = AnimatedSwitch(enabled)

            toggle_switch.setToolTip(
                "Kural aktif" if enabled else "Kural devre dışı"
            )

            toggle_switch.toggled.connect(
                lambda checked, rid=rule["id"]:
                self.toggle_requested.emit(rid, checked)
            )

            # Delete button

            delete_button = QPushButton("Sil")
            delete_button.setObjectName("secondary_button")

            delete_button.clicked.connect(
                lambda checked=False, rid=rule["id"]:
                self.delete_rule_requested.emit(rid)
            )

            # Actions widget

            actions_widget = QWidget()

            actions_layout = QHBoxLayout(actions_widget)
            actions_layout.setContentsMargins(4, 2, 4, 2)
            actions_layout.setSpacing(8)

            actions_layout.addWidget(toggle_switch)
            actions_layout.addWidget(delete_button)

            actions_layout.setAlignment(
                Qt.AlignmentFlag.AlignCenter
            )

            self.rules_table.setCellWidget(
                row,
                5,
                actions_widget
            )

            self.rules_table.setRowHeight(row, 45)
