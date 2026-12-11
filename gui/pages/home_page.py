from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QFrame
)


class HomePage(QWidget):

    start_requested = Signal()
    pause_requested = Signal()
    resume_requested = Signal()
    stop_requested = Signal()
    folder_selection_requested = Signal()

    def __init__(self):
        super().__init__()
        self.stat_labels = {}
        self.create_ui()


    def create_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 15, 0, 0)
        layout.setSpacing(18)

        description = QLabel(
            "Dosyalarını güvenli ve otomatik şekilde düzenle."
        )
        description.setObjectName("description")
        layout.addWidget(description)

        # Source folder

        folder_card = QFrame()
        folder_card.setObjectName("card")

        folder_layout = QVBoxLayout(folder_card)
        folder_layout.setContentsMargins(20, 18, 20, 18)

        folder_title = QLabel("Kaynak Klasör")
        folder_title.setObjectName("section_title")

        self.folder_path_label = QLabel(
            "Henüz klasör seçilmedi"
        )
        self.folder_path_label.setObjectName("description")
        self.folder_path_label.setWordWrap(True)

        select_button = QPushButton("Klasör Seç")
        select_button.setObjectName("secondary_button")
        select_button.clicked.connect(
            self.folder_selection_requested.emit
        )

        folder_layout.addWidget(folder_title)
        folder_layout.addWidget(self.folder_path_label)
        folder_layout.addWidget(
            select_button,
            alignment=Qt.AlignmentFlag.AlignLeft
        )

        layout.addWidget(folder_card)

        # Statistics

        stats_layout = QGridLayout()
        stats_layout.setSpacing(15)

        self.add_stat_card(
            stats_layout, 0, 0,
            "Motor Durumu", "engine_state", "Hazır"
        )

        self.add_stat_card(
            stats_layout, 0, 1,
            "Bekleyen Görev", "pending_tasks", "0"
        )

        self.add_stat_card(
            stats_layout, 1, 0,
            "Tamamlanan İşlem", "completed_tasks", "0"
        )

        self.add_stat_card(
            stats_layout, 1, 1,
            "Başarısız İşlem", "failed_tasks", "0"
        )

        self.add_stat_card(
            stats_layout, 2, 0,
            "Atlanan İşlem", "skipped_tasks", "0"
        )

        layout.addLayout(stats_layout)

        # Controls

        controls_layout = QHBoxLayout()

        start_button = QPushButton("Başlat")
        start_button.setObjectName("primary_button")
        start_button.clicked.connect(
            self.start_requested.emit
        )

        self.pause_button = QPushButton("Duraklat")
        self.pause_button.setObjectName("secondary_button")
        self.pause_button.clicked.connect(
            self.pause_requested.emit
        )

        self.resume_button = QPushButton("Devam Ettir")
        self.resume_button.setObjectName("secondary_button")
        self.resume_button.clicked.connect(
            self.resume_requested.emit
        )

        self.stop_button = QPushButton("Durdur")
        self.stop_button.setObjectName("secondary_button")
        self.stop_button.clicked.connect(
            self.stop_requested.emit
        )

        controls_layout.addWidget(start_button)
        controls_layout.addWidget(self.pause_button)
        controls_layout.addWidget(self.resume_button)
        controls_layout.addWidget(self.stop_button)

        layout.addLayout(controls_layout)
        layout.addStretch()

    def add_stat_card(
            self, layout, row, column, title, key, value
    ):
        card = QFrame()
        card.setObjectName("stat_card")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 15, 18, 15)

        title_label = QLabel(title)
        title_label.setObjectName("description")

        value_label = QLabel(value)
        value_label.setStyleSheet(
            "font-size: 23px; font-weight: bold; color: #C8AEFF;"
        )

        self.stat_labels[key] = value_label

        card_layout.addWidget(title_label)
        card_layout.addWidget(value_label)

        layout.addWidget(card, row, column)