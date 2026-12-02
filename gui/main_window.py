
import sys

from pathlib import PureWindowsPath
from PySide6.QtGui import QPainter, QColor
from gui.engine_client import EngineClient
from core.engine_launcher import EngineLauncher

from core.startup_manager import StartupManager
from core.config_manager import load_config, save_config
from gui.startup_notice_dialog import StartupNoticeDialog

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QCheckBox,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QFrame,
    QFileDialog,
    QMessageBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QDialog,
    QLineEdit,
    QDialogButtonBox
)


from PySide6.QtCore import (
    Qt,
    QTimer,
    QEasingCurve,
    QPropertyAnimation,
    Property,
    Signal,
    QRectF
)


class AnimatedSwitch(QWidget):

    toggled = Signal(bool)

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)

        self.setFixedSize(48, 26)
        self.setCursor(Qt.PointingHandCursor)

        self._checked = bool(checked)
        self._offset = 1.0 if checked else 0.0

        self.animation = QPropertyAnimation(
            self, b"offset", self
        )

        self.animation.setDuration(160)
        self.animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

    def get_offset(self):
        return self._offset

    def set_offset(self, value):
        self._offset = value
        self.update()

    offset = Property(
        float,
        get_offset,
        set_offset
    )

    def setChecked(self, checked):
        self._checked = bool(checked)

        self.animation.stop()
        self.animation.setStartValue(self._offset)
        self.animation.setEndValue(
            1.0 if self._checked else 0.0
        )
        self.animation.start()

    def isChecked(self):
        return self._checked

    def mousePressEvent(self, event):

        if event.button() == Qt.LeftButton:

            self.setChecked(not self._checked)
            self.toggled.emit(self._checked)

            event.accept()
            return

        super().mousePressEvent(event)

    def paintEvent(self, event):

        painter = QPainter(self)
        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        # Arka plan
        track_color = (
            QColor("#8057D8")
            if self._checked
            else QColor("#51446F")
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)

        painter.drawRoundedRect(
            QRectF(1, 1, 46, 24),
            12, 12
        )

        # Hareket eden yuvarlak düğme
        knob_size = 18

        x = 3 + self._offset * 24
        y = 4

        painter.setBrush(QColor("#F0EDF8"))

        painter.drawEllipse(
            QRectF(x, y, knob_size, knob_size)
        )

        painter.end()



class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("SmartFile Organizer")
        self.resize(1100, 720)
        self.setMinimumSize(850, 600)
        self.rules_button = None

        self.selected_folder = None
        self.engine_client = EngineClient()

        self.startup_manager = StartupManager()
        self.config = load_config()

        self.stat_labels = {}

        self.header_status_label = None
        self.folder_path_label = None

        self.pause_button = None
        self.resume_button = None
        self.stop_button = None
        self.settings_button = None

        self.home_button = None
        self.history_button = None
        self.history_table = None

        self.create_ui()

        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self.refresh_status)
        self.status_timer.start(1000)

    def create_ui(self):

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(25, 20, 25, 20)
        main_layout.setSpacing(15)

        # Header

        header = QHBoxLayout()

        title = QLabel("SmartFile Organizer")
        title.setObjectName("title")

        self.header_status_label = QLabel("● Bağlantı bekleniyor")
        self.header_status_label.setObjectName("status")

        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.header_status_label)

        main_layout.addLayout(header)

        # Navigation

        navigation = QHBoxLayout()
        navigation.setSpacing(10)

        self.home_button = QPushButton("⌂  Ana Sayfa")
        self.home_button.setObjectName("nav_button")
        self.home_button.setCheckable(True)
        self.home_button.setChecked(True)
        self.home_button.clicked.connect(
            lambda: self.change_page(0)
        )

        self.history_button = QPushButton("◷  Geçmiş")
        self.history_button.setObjectName("nav_button")
        self.history_button.setCheckable(True)
        self.history_button.clicked.connect(
            lambda: self.change_page(1)
        )

        self.rules_button = QPushButton("⚙  Kurallar")
        self.rules_button.setObjectName("nav_button")
        self.rules_button.setCheckable(True)

        self.rules_button.clicked.connect(
            lambda: self.change_page(2)
        )

        self.settings_button = QPushButton("⚙  Ayarlar")
        self.settings_button.setObjectName("nav_button")
        self.settings_button.setCheckable(True)

        self.settings_button.clicked.connect(
            lambda: self.change_page(3)
        )


        navigation.addWidget(self.home_button)
        navigation.addWidget(self.history_button)
        navigation.addWidget(self.rules_button)

        navigation.addStretch()

        navigation.addWidget(self.settings_button)

        main_layout.addLayout(navigation)

        # Pages

        self.pages = QStackedWidget()

        self.home_page = self.create_home_page()
        self.history_page = self.create_history_page()
        self.rules_page = self.create_rules_page()
        self.settings_page = self.create_settings_page()

        self.pages.addWidget(self.home_page)
        self.pages.addWidget(self.history_page)
        self.pages.addWidget(self.rules_page)
        self.pages.addWidget(self.settings_page)



        main_layout.addWidget(self.pages)

        self.setStyleSheet("""
            QMainWindow {
                background-color: #171525;
            }

            QWidget {
                color: #F0EDF8;
                font-family: Segoe UI;
                font-size: 13px;
            }

            QLabel#title {
                font-size: 25px;
                font-weight: bold;
                color: #E9DFFF;
            }

            QLabel#description {
                color: #AAA3BD;
            }

            QLabel#status {
                color: #B69AFF;
                font-weight: bold;
            }

            QLabel#section_title {
                font-size: 16px;
                font-weight: bold;
                color: #E5D9FF;
            }

            QFrame#card, QFrame#stat_card {
                background-color: #242137;
                border: 1px solid #393251;
                border-radius: 12px;
            }

            QPushButton {
                padding: 10px 18px;
                border-radius: 8px;
                font-weight: bold;
            }

            QPushButton#primary_button {
                background-color: #8057D8;
                color: white;
                border: none;
            }

            QPushButton#primary_button:hover {
                background-color: #9672E8;
            }

            QPushButton#secondary_button {
                background-color: #393251;
                color: #EDE7FA;
                border: 1px solid #51446F;
            }

            QPushButton#secondary_button:hover {
                background-color: #4A3C68;
            }

            QPushButton#nav_button {
                background-color: #242137;
                color: #BEB5D3;
                border: 1px solid #393251;
                padding: 12px 22px;
            }

            QPushButton#nav_button:hover {
                background-color: #393251;
            }

            QPushButton#nav_button:checked {
                background-color: #8057D8;
                color: white;
                border: 1px solid #A78AEF;
            }

            QTableWidget {
                background-color: #242137;
                alternate-background-color: #2B2740;
                color: #EDE7FA;
                border: 1px solid #393251;
                border-radius: 10px;
                gridline-color: #393251;
                selection-background-color: #59418C;
                selection-color: white;
            }

            QHeaderView::section {
                background-color: #393251;
                color: #E9DFFF;
                padding: 10px;
                border: none;
                font-weight: bold;
            }

            QTableCornerButton::section {
                background-color: #393251;
                border: none;
            }
        """)

    def create_home_page(self):

        page = QWidget()
        layout = QVBoxLayout(page)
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
        select_button.clicked.connect(self.select_folder)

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

        layout.addLayout(stats_layout)

        # Controls

        controls_layout = QHBoxLayout()

        start_button = QPushButton("Başlat")
        start_button.setObjectName("primary_button")
        start_button.clicked.connect(self.start_engine)

        self.pause_button = QPushButton("Duraklat")
        self.pause_button.setObjectName("secondary_button")
        self.pause_button.clicked.connect(self.pause_engine)

        self.resume_button = QPushButton("Devam Ettir")
        self.resume_button.setObjectName("secondary_button")
        self.resume_button.clicked.connect(self.resume_engine)

        self.stop_button = QPushButton("Durdur")
        self.stop_button.setObjectName("secondary_button")
        self.stop_button.clicked.connect(self.stop_engine)

        controls_layout.addWidget(start_button)
        controls_layout.addWidget(self.pause_button)
        controls_layout.addWidget(self.resume_button)
        controls_layout.addWidget(self.stop_button)

        layout.addLayout(controls_layout)
        layout.addStretch()

        return page

    def create_history_page(self):

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 15, 0, 0)
        layout.setSpacing(15)

        # Page header

        header = QHBoxLayout()

        title = QLabel("Dosya İşlem Geçmişi")
        title.setObjectName("section_title")

        refresh_button = QPushButton("Yenile")
        refresh_button.setObjectName("secondary_button")
        refresh_button.clicked.connect(self.refresh_history)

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

        header = self.history_table.horizontalHeader()

        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        header.setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            4, QHeaderView.ResizeMode.ResizeToContents
        )

        self.history_table.verticalHeader().setVisible(False)

        layout.addWidget(self.history_table)

        return page

    def change_page(self, index):

        self.pages.setCurrentIndex(index)

        self.home_button.setChecked(index == 0)
        self.history_button.setChecked(index == 1)
        self.rules_button.setChecked(index == 2)
        self.settings_button.setChecked(index == 3)

        if index == 1:
            self.refresh_history()

        if index == 2:
            self.refresh_rules()

    def refresh_history(self):

        try:
            if not self.engine_client.connected:
                self.engine_client.connect()

            records = self.engine_client.get_history(limit=200)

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

            if self.history_table.rowCount() == 0:
                self.statusBar().showMessage(
                    "Henüz gösterilecek dosya işlemi bulunmuyor."
                )
            else:
                self.statusBar().showMessage(
                    f"{self.history_table.rowCount()} kayıt yüklendi."
                )

        except (ConnectionError, OSError, EOFError, RuntimeError) as error:

            QMessageBox.warning(
                self,
                "Geçmiş Yüklenemedi",
                str(error)
            )

    def select_folder(self):

        folder = QFileDialog.getExistingDirectory(
            self,
            "Kaynak Klasör Seç"
        )

        if not folder:
            return

        try:
            if not self.engine_client.connected:
                self.engine_client.connect()

            response = self.engine_client.send_command(
                "set_source_folder",
                source_folder=folder
            )

            if response.get("status") != "success":
                QMessageBox.warning(
                    self,
                    "Klasör Seçilemedi",
                    response.get("message", "Bilinmeyen hata.")
                )
                return

            self.selected_folder = folder
            self.folder_path_label.setText(folder)

            QMessageBox.information(
                self,
                "Başarılı",
                "Kaynak klasör başarıyla ayarlandı."
            )

        except (ConnectionError, OSError) as error:
            QMessageBox.critical(
                self,
                "Bağlantı Hatası",
                str(error)
            )

    def start_engine(self):

        try:
            response = self.engine_client.send_command("start")

            if response.get("status") == "success":
                QMessageBox.information(
                    self,
                    "Başarılı",
                    "Engine başlatıldı."
                )
                self.refresh_status()

            else:
                QMessageBox.warning(
                    self,
                    "Başlatma Hatası",
                    response.get("message", "Bilinmeyen hata.")
                )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Hata",
                str(error)
            )

    def refresh_status(self):

        try:
            if not self.engine_client.connected:
                self.engine_client.connect()

            response = self.engine_client.send_command("status")

            if response.get("status") != "success":
                raise RuntimeError("Motor durum bilgisi alınamadı.")

            data = response.get("data", {})
            task_manager = data.get("task_manager", {})

            state = data.get("engine_state", "unknown")

            state_names = {
                "created": "Hazır",
                "running": "Çalışıyor",
                "paused": "Duraklatıldı",
                "stopped": "Durduruldu",
                "stopping": "Durduruluyor"
            }

            display_state = state_names.get(state, state)

            self.stat_labels["engine_state"].setText(display_state)

            self.stat_labels["pending_tasks"].setText(
                str(task_manager.get("pending_tasks", 0))
            )

            self.stat_labels["completed_tasks"].setText(
                str(task_manager.get("completed_tasks", 0))
            )

            self.stat_labels["failed_tasks"].setText(
                str(task_manager.get("failed_tasks", 0))
            )

            self.header_status_label.setText(
                f"● Motor {display_state.lower()}"
            )

        except (ConnectionError, OSError, EOFError, RuntimeError):
            self.header_status_label.setText("● Bağlantı yok")
            self.stat_labels["engine_state"].setText("Bağlantı yok")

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

    def pause_engine(self):

        try:
            response = self.engine_client.send_command("pause")

            if response.get("status") != "success":
                QMessageBox.warning(
                    self, "Hata", response.get("message", "İşlem başarısız.")
                )

            self.refresh_status()

        except Exception as error:
            QMessageBox.critical(self, "Hata", str(error))

    def resume_engine(self):

        try:
            response = self.engine_client.send_command("resume")

            if response.get("status") != "success":
                QMessageBox.warning(
                    self, "Hata", response.get("message", "İşlem başarısız.")
                )

            self.refresh_status()

        except Exception as error:
            QMessageBox.critical(self, "Hata", str(error))

    def stop_engine(self):

        reply = QMessageBox.question(
            self,
            "Motoru Durdur",
            "Motoru tamamen durdurmak istediğine emin misin?",
            QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            self.status_timer.stop()

            response = self.engine_client.send_command("stop")

            if response.get("status") == "success":

                self.status_timer.start(1000)

                self.stat_labels["engine_state"].setText("Durduruldu")
                self.header_status_label.setText("● Motor durduruldu")

                QMessageBox.information(
                    self,
                    "Başarılı",
                    "Motor güvenli şekilde durduruldu."
                )

            else:
                self.status_timer.start(1000)

                QMessageBox.warning(
                    self,
                    "Durdurma Hatası",
                    response.get("message", "Bilinmeyen hata.")
                )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Hata",
                str(error)
            )

    def create_rules_page(self):

        page = QWidget()
        layout = QVBoxLayout(page)

        title = QLabel("Kural Yönetimi")
        title.setObjectName("section_title")

        description = QLabel(
            "Dosyaların için özel düzenleme kurallarını yönet."
        )
        description.setObjectName("description")

        # Üst bölüm
        header_layout = QHBoxLayout()

        header_layout.addWidget(title)
        header_layout.addStretch()

        self.refresh_rules_button = QPushButton("Yenile")
        self.refresh_rules_button.setObjectName("secondary_button")
        self.refresh_rules_button.clicked.connect(self.refresh_rules)

        self.add_rule_button = QPushButton("+ Yeni Kural")
        self.add_rule_button.setObjectName("primary_button")
        self.add_rule_button.clicked.connect(self.open_add_rule_dialog)

        header_layout.addWidget(self.add_rule_button)

        header_layout.addWidget(self.refresh_rules_button)

        layout.addLayout(header_layout)
        layout.addWidget(description)

        # Kural tablosu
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
            QHeaderView.Stretch
        )

        self.rules_table.setEditTriggers(
            QAbstractItemView.NoEditTriggers
        )

        self.rules_table.setSelectionBehavior(
            QAbstractItemView.SelectRows
        )

        self.rules_table.setAlternatingRowColors(True)

        layout.addWidget(self.rules_table)

        return page

    def refresh_rules(self):

        try:

            if not self.engine_client.connected:
                self.engine_client.connect()

            rules = self.engine_client.get_rules()

            self.rules_table.setRowCount(len(rules))

            for row, rule in enumerate(rules):

                enabled = rule["enabled"]

                # Tablo bilgileri
                values = [
                    rule["name"],
                    ", ".join(rule["keywords"]),
                    rule["target_folder"],
                    str(rule["priority"]),
                    "Aktif" if enabled else "Devre dışı"
                ]

                for column, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    item.setTextAlignment(Qt.AlignCenter)

                    self.rules_table.setItem(
                        row,
                        column,
                        item
                    )

                # Animasyonlu aktif / pasif anahtarı
                toggle_switch = AnimatedSwitch(enabled)

                toggle_switch.setToolTip(
                    "Kural aktif" if enabled else "Kural devre dışı"
                )

                toggle_switch.toggled.connect(
                    lambda checked,
                           rid=rule["id"]:
                    self.toggle_rule(rid, not checked)
                )

                # Sil butonu
                delete_button = QPushButton("Sil")
                delete_button.setObjectName("secondary_button")

                delete_button.clicked.connect(
                    lambda checked=False,
                           rid=rule["id"]:
                    self.delete_rule(rid)
                )

                # İşlemler alanı
                actions_widget = QWidget()

                actions_layout = QHBoxLayout(actions_widget)
                actions_layout.setContentsMargins(4, 2, 4, 2)
                actions_layout.setSpacing(8)

                actions_layout.addWidget(toggle_switch)
                actions_layout.addWidget(delete_button)

                actions_layout.setAlignment(Qt.AlignCenter)

                self.rules_table.setCellWidget(
                    row,
                    5,
                    actions_widget
                )

                self.rules_table.setRowHeight(row, 45)

        except Exception as error:

            QMessageBox.warning(
                self,
                "Kural Yükleme Hatası",
                str(error)
            )

    def open_add_rule_dialog(self):

        dialog = QDialog(self)
        dialog.setWindowTitle("Yeni Kural")
        dialog.setMinimumWidth(400)

        layout = QVBoxLayout(dialog)

        # Kural adı
        layout.addWidget(QLabel("Kural Adı"))

        name_input = QLineEdit()
        name_input.setPlaceholderText("Örn: Python Projeleri")
        layout.addWidget(name_input)

        # Anahtar kelimeler
        layout.addWidget(QLabel("Anahtar Kelimeler"))

        keywords_input = QLineEdit()
        keywords_input.setPlaceholderText("python, py, script")
        layout.addWidget(keywords_input)

        # Hedef klasör
        layout.addWidget(QLabel("Hedef Klasör"))

        target_input = QLineEdit()
        target_input.setPlaceholderText("Örn: PythonProjeleri")
        layout.addWidget(target_input)

        # Butonlar
        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel
        )

        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        layout.addWidget(buttons)

        if dialog.exec() != QDialog.Accepted:
            return

        name = name_input.text().strip()

        keywords = [
            keyword.strip()
            for keyword in keywords_input.text().split(",")
            if keyword.strip()
        ]

        target_folder = target_input.text().strip()

        try:

            self.engine_client.add_rule(
                name=name,
                keywords=keywords,
                target_folder=target_folder
            )

            self.refresh_rules()

            QMessageBox.information(
                self,
                "Başarılı",
                "Yeni kural başarıyla oluşturuldu."
            )

        except Exception as error:

            QMessageBox.warning(
                self,
                "Kural Oluşturma Hatası",
                str(error)
            )

    def delete_rule(self, rule_id):

        answer = QMessageBox.question(
            self,
            "Kuralı Sil",
            "Bu kuralı silmek istediğine emin misin?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if answer != QMessageBox.Yes:
            return

        try:

            self.engine_client.delete_rule(rule_id)

            self.refresh_rules()

            QMessageBox.information(
                self,
                "Başarılı",
                "Kural başarıyla silindi."
            )

        except Exception as error:

            QMessageBox.warning(
                self,
                "Silme Hatası",
                str(error)
            )

    def toggle_rule(self, rule_id, current_state):

        try:

            self.engine_client.set_rule_enabled(
                rule_id,
                not current_state
            )

            self.refresh_rules()

        except Exception as error:

            QMessageBox.warning(
                self,
                "Kural Güncelleme Hatası",
                str(error)
            )

    def create_settings_page(self):

        page = QWidget()

        layout = QVBoxLayout(page)
        layout.setSpacing(15)

        title = QLabel("Ayarlar")
        title.setObjectName("section_title")

        description = QLabel(
            "SmartFile Organizer uygulamasının genel ayarlarını yönetin."
        )
        description.setObjectName("description")

        startup_title = QLabel("Windows Başlangıcı")
        startup_title.setObjectName("section_title")

        startup_description = QLabel(
            "Bu özellik etkinleştirildiğinde SmartFile Organizer, "
            "Windows oturumu açıldığında otomatik olarak başlar. "
            "Motor, uygulamanın arayüzü kapalı olsa bile çalışmaya devam eder."
        )
        startup_description.setObjectName("description")
        startup_description.setWordWrap(True)

        switch_layout = QHBoxLayout()
        switch_layout.setSpacing(12)

        switch_label = QLabel(
            "Windows ile otomatik başlat"
        )
        switch_label.setObjectName("description")

        self.startup_switch = AnimatedSwitch(
            checked=self.config["start_with_windows"]
        )

        self.startup_switch.toggled.connect(
            self.handle_startup_toggle
        )

        switch_layout.addWidget(switch_label)
        switch_layout.addStretch()
        switch_layout.addWidget(self.startup_switch)

        self.startup_status_label = QLabel()
        self.startup_status_label.setObjectName("description")

        self.update_startup_status(
            self.config["start_with_windows"]
        )

        self.startup_info_button = QPushButton(
            "Otomatik başlatma hakkında bilgi"
        )
        self.startup_info_button.setObjectName("secondary_button")

        self.startup_info_button.clicked.connect(
            self.show_startup_notice
        )

        if self.config["startup_notice_acknowledged"]:
            self.startup_info_button.hide()

        layout.addWidget(title)
        layout.addWidget(description)
        layout.addSpacing(15)
        layout.addWidget(startup_title)
        layout.addWidget(startup_description)
        layout.addSpacing(8)
        layout.addLayout(switch_layout)
        layout.addWidget(self.startup_status_label)
        layout.addWidget(self.startup_info_button)

        layout.addStretch()

        return page

    def handle_startup_toggle(self, enabled):

        if enabled:
            self.enable_startup()
        else:
            self.disable_startup()

    def show_startup_notice(self):

        self.config["startup_notice_shown"] = True
        save_config(self.config)

        dialog = StartupNoticeDialog(self)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.config["startup_notice_acknowledged"] = True
            save_config(self.config)

            self.startup_info_button.hide()

            return True

        return False

    def enable_startup(self):

        if not self.config["startup_notice_acknowledged"]:

            if not self.config["startup_notice_shown"]:

                if not self.show_startup_notice():
                    self.startup_switch.setChecked(False)
                    self.update_startup_status(False)
                    return

            else:

                self.startup_switch.setChecked(False)
                self.update_startup_status(False)

                QMessageBox.information(
                    self,
                    "Bilgilendirme Gerekli",
                    "Otomatik başlatmayı etkinleştirmeden önce "
                    "bilgilendirmeyi okuyup onaylamalısınız. "
                    "Bilgilendirme Ayarlar bölümündeki bilgi "
                    "butonundan açılabilir."
                )
                return

        if self.startup_manager.enable():

            self.config["start_with_windows"] = True
            save_config(self.config)

            self.update_startup_status(True)

            QMessageBox.information(
                self,
                "Otomatik Başlatma",
                "SmartFile Organizer Windows başlangıcına eklendi."
            )

        else:

            self.startup_switch.setChecked(False)

            self.config["start_with_windows"] = False
            save_config(self.config)

            self.update_startup_status(False)

            QMessageBox.warning(
                self,
                "İşlem Başarısız",
                "Windows başlangıç görevi oluşturulamadı.\n\n"
                f"Hata ayrıntısı:\n{self.startup_manager.last_error}"
            )

    def disable_startup(self):

        if self.startup_manager.disable():

            self.config["start_with_windows"] = False
            save_config(self.config)

            self.update_startup_status(False)

            QMessageBox.information(
                self,
                "Otomatik Başlatma",
                "SmartFile Organizer Windows başlangıcından kaldırıldı."
            )

        else:

            self.startup_switch.setChecked(True)
            self.update_startup_status(True)

            QMessageBox.warning(
                self,
                "İşlem Başarısız",
                "Windows başlangıç görevi kaldırılamadı."
            )

    def update_startup_status(self, enabled):

        if enabled:
            self.startup_status_label.setText(
                "Durum: Windows başlangıcında etkin"
            )
        else:
            self.startup_status_label.setText(
                "Durum: Otomatik başlatma kapalı"
            )


def main():

    app = QApplication(sys.argv)

    launcher = EngineLauncher()

    if not launcher.start():
        QMessageBox.critical(
            None,
            "Motor Başlatma Hatası",
            "SmartFile Organizer motoru başlatılamadı."
        )
        sys.exit(1)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
