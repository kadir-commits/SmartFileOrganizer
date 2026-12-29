import sys

from pathlib import Path

from gui.engine_client import EngineClient
from core.engine_launcher import EngineLauncher
from core.startup_manager import StartupManager
from core.config_manager import load_config, save_config
from gui.startup_notice_dialog import StartupNoticeDialog

from gui.pages.rules_page import RulesPage
from gui.pages.settings_page import SettingsPage
from gui.pages.history_page import HistoryPage
from gui.styles.theme import APP_STYLE
from gui.pages.home_page import HomePage

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QMessageBox,
    QStackedWidget,
    QDialog,
    QLineEdit,
    QDialogButtonBox
)

from PySide6.QtCore import QTimer



class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("SmartFile Organizer")
        self.resize(1100, 720)
        self.setMinimumSize(850, 600)

        self.rules_button = None

        self.config = load_config()
        self.selected_folder = self.config.get("source_folder", "")

        if (
            not self.selected_folder
            or not Path(self.selected_folder).expanduser().is_dir()
        ):
            self.selected_folder = ""
            self.config["source_folder"] = ""
            save_config(self.config)

        self.source_folder_valid = bool(self.selected_folder)

        self.engine_client = EngineClient()
        self.engine_launcher = EngineLauncher()
        self.startup_manager = StartupManager()

        self.header_status_label = None

        self.pause_button = None
        self.resume_button = None
        self.stop_button = None
        self.settings_button = None

        self.home_button = None
        self.history_button = None
        self.history_table = None

        self.create_ui()

        if self.selected_folder:
            self.home_page.folder_path_label.setText(
                self.selected_folder
            )

        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self.refresh_status)

        if self.source_folder_valid:
            try:
                self.ensure_engine_server()

                response = self.engine_client.send_command(
                    "set_source_folder",
                    source_folder=self.selected_folder
                )

                if response.get("status") != "success":
                    raise RuntimeError(
                        response.get(
                            "message",
                            "Motor yapılandırılamadı."
                        )
                    )

            except (
                ConnectionError,
                OSError,
                EOFError,
                RuntimeError
            ) as error:

                self.header_status_label.setText(
                    "● Bağlantı yok"
                )

                print(
                    f"EngineServer başlatma hatası: {error}"
                )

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

        self.header_status_label = QLabel(
            "● Bağlantı bekleniyor"
        )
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

        self.home_page = HomePage()

        self.home_page.start_requested.connect(
            self.start_engine
        )

        self.home_page.pause_requested.connect(
            self.pause_engine
        )

        self.home_page.resume_requested.connect(
            self.resume_engine
        )

        self.home_page.stop_requested.connect(
            self.stop_engine
        )

        self.home_page.folder_selection_requested.connect(
            self.select_folder
        )

        self.history_page = HistoryPage()

        self.history_page.refresh_requested.connect(
            self.refresh_history
        )

        self.history_page.operation_selected.connect(
            self.on_operation_selected
        )

        self.history_page.rollback_requested.connect(
            self.rollback_operation
        )

        self.rules_page = RulesPage()

        self.rules_page.refresh_requested.connect(
            self.refresh_rules
        )

        self.rules_page.add_rule_requested.connect(
            self.open_add_rule_dialog
        )

        self.rules_page.delete_rule_requested.connect(
            self.delete_rule
        )

        self.rules_page.toggle_requested.connect(
            self.toggle_rule
        )

        self.settings_page = SettingsPage(
            startup_enabled=self.config["start_with_windows"],
            notice_acknowledged=self.config[
                "startup_notice_acknowledged"
            ]
        )

        self.settings_page.startup_toggle_requested.connect(
            self.handle_startup_toggle
        )

        self.settings_page.startup_info_requested.connect(
            self.show_startup_notice
        )

        self.pages.addWidget(self.home_page)
        self.pages.addWidget(self.history_page)
        self.pages.addWidget(self.rules_page)
        self.pages.addWidget(self.settings_page)

        main_layout.addWidget(self.pages)

        self.setStyleSheet(APP_STYLE)

    def change_page(self, index):

        self.pages.setCurrentIndex(index)

        self.home_button.setChecked(index == 0)
        self.history_button.setChecked(index == 1)
        self.rules_button.setChecked(index == 2)
        self.settings_button.setChecked(index == 3)

        if index == 1:
            QTimer.singleShot(0, self.refresh_history)

        if index == 2:
            self.refresh_rules()

    def refresh_history(self):

        if not self.selected_folder:
            self.history_page.display_operations([])

            self.statusBar().showMessage(
                "Kaynak klasör seçilmedi."
            )

            return

        try:
            self.ensure_engine_server()

            operations = self.engine_client.get_operations(
                limit=100,
                source_folder=self.selected_folder
            )

            row_count = self.history_page.display_operations(
                operations
            )

            if row_count == 0:
                self.statusBar().showMessage(
                    "Henüz gösterilecek operasyon bulunmuyor."
                )
            else:
                self.statusBar().showMessage(
                    f"{row_count} operasyon yüklendi."
                )

        except (
                ConnectionError,
                OSError,
                EOFError,
                RuntimeError
        ) as error:

            QMessageBox.warning(
                self,
                "Geçmiş Yüklenemedi",
                str(error)
            )


    def on_operation_selected(self, operation_id):

        self.statusBar().showMessage(
            f"Operasyon seçildi: {operation_id}"
        )

    def rollback_operation(self, operation_id):

        if not self.selected_folder:
            QMessageBox.warning(
                self,
                "Geri Alma",
                "Önce bir kaynak klasör seçmelisin."
            )
            return

        operation = self.history_page.operations.get(
            operation_id
        )

        if operation is None:
            QMessageBox.warning(
                self,
                "Geri Alma",
                "Operasyon bilgisi bulunamadı."
            )
            return

        if not operation.get("rollback_available", False):
            QMessageBox.information(
                self,
                "Geri Alma",
                "Bu operasyon için geri alma işlemi kullanılamıyor."
            )
            return

        reply = QMessageBox.question(
            self,
            "Operasyonu Geri Al",
            "Bu operasyondaki taşınmış dosyalar eski konumlarına "
            "geri taşınacak.\n\n"
            "Bu işlemi gerçekleştirmek istediğine emin misin?",
            QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        self.status_timer.stop()

        try:
            self.ensure_engine_server()

            result = self.engine_client.rollback_operation(
                operation_id
            )

            successful = result.get("successful", [])
            failed = result.get("failed", [])
            cleanup_failed = result.get("cleanup_failed", [])

            self.refresh_history()

            if failed or cleanup_failed:
                self.statusBar().showMessage(
                    "Geri alma işlemi tamamlandı; bazı sorunlar var."
                )
            else:
                self.statusBar().showMessage(
                    "Geri alma işlemi tamamlandı."
                )

            if failed and cleanup_failed:
                QMessageBox.warning(
                    self,
                    "Geri Alma Kısmen Tamamlandı",
                    f"Başarıyla geri alınan dosya: {len(successful)}\n"
                    f"Geri alınamayan dosya: {len(failed)}\n"
                    f"Temizlenemeyen geçici dosya: {len(cleanup_failed)}\n\n"
                    "Bazı dosyalar geri alınamadı ve bazı geçici "
                    "dosyalar temizlenemedi. Ayrıntılar için "
                    "işlem geçmişini kontrol et."
                )

            elif failed:
                QMessageBox.warning(
                    self,
                    "Geri Alma Kısmen Tamamlandı",
                    f"Başarıyla geri alınan dosya: {len(successful)}\n"
                    f"Geri alınamayan dosya: {len(failed)}\n\n"
                    "Bazı dosyalar geri alınamadı. "
                    "Ayrıntılar için işlem geçmişini kontrol et."
                )

            elif cleanup_failed:
                QMessageBox.warning(
                    self,
                    "Geri Alma Başarılı - Temizlik Uyarısı",
                    f"Başarıyla geri alınan dosya: {len(successful)}\n"
                    f"Temizlenemeyen geçici dosya: {len(cleanup_failed)}\n\n"
                    "Dosyalar eski konumlarına geri taşındı ancak "
                    "bazı geçici dosyalar temizlenemedi. "
                    "Daha sonra tekrar deneyebilirsin."
                )

            else:
                QMessageBox.information(
                    self,
                    "Geri Alma Başarılı",
                    f"{len(successful)} dosya başarıyla "
                    "eski konumuna taşındı."
                )

        except (
                ConnectionError,
                OSError,
                EOFError,
                RuntimeError,
                ValueError
        ) as error:

            QMessageBox.warning(
                self,
                "Geri Alma Başarısız",
                str(error)
            )

        except Exception as error:

            QMessageBox.critical(
                self,
                "Beklenmeyen Hata",
                f"Geri alma sırasında beklenmeyen bir hata oluştu:\n\n"
                f"{error}"
            )

        finally:
            self.status_timer.start(1000)
            self.refresh_status()

    def select_folder(self):

        folder = QFileDialog.getExistingDirectory(
            self,
            "Kaynak Klasör Seç"
        )

        if not folder:
            return

        try:
            self.ensure_engine_server()

            response = self.engine_client.send_command(
                "set_source_folder",
                source_folder=folder
            )

            if response.get("status") != "success":
                QMessageBox.warning(
                    self,
                    "Klasör Seçilemedi",
                    response.get(
                        "message",
                        "Bilinmeyen hata."
                    )
                )
                return

            self.selected_folder = folder
            self.home_page.folder_path_label.setText(folder)

            self.config["source_folder"] = folder
            self.source_folder_valid = True

            save_config(self.config)
            self.refresh_status()

            QMessageBox.information(
                self,
                "Başarılı",
                "Kaynak klasör başarıyla ayarlandı."
            )

        except (
            ConnectionError,
            OSError,
            EOFError,
            RuntimeError
        ) as error:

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
                    response.get(
                        "message",
                        "Bilinmeyen hata."
                    )
                )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Hata",
                str(error)
            )

    def refresh_status(self):

        if not self.selected_folder:
            self.home_page.stat_labels[
                "engine_state"
            ].setText("Klasör seçilmedi")

            self.home_page.stat_labels[
                "pending_tasks"
            ].setText("0")

            self.home_page.stat_labels[
                "completed_tasks"
            ].setText("0")

            self.home_page.stat_labels[
                "failed_tasks"
            ].setText("0")

            self.home_page.stat_labels[
                "skipped_tasks"
            ].setText("0")

            self.header_status_label.setText(
                "● Klasör seçilmedi"
            )

            return

        try:
            if not self.engine_client.connected:
                self.engine_client.connect()

            response = self.engine_client.send_command(
                "status"
            )

            if response.get("status") != "success":
                raise RuntimeError(
                    "Motor durum bilgisi alınamadı."
                )

            data = response.get("data", {})
            task_manager = data.get("task_manager", {})
            state = data.get("engine_state", "unknown")

            if state == "unconfigured":
                self.selected_folder = ""
                self.config["source_folder"] = ""
                self.source_folder_valid = False

                save_config(self.config)

                self.home_page.folder_path_label.setText(
                    "Kaynak klasör seçilmedi"
                )

                self.home_page.stat_labels[
                    "engine_state"
                ].setText("Klasör seçilmedi")

                self.home_page.stat_labels[
                    "pending_tasks"
                ].setText("0")

                self.home_page.stat_labels[
                    "completed_tasks"
                ].setText("0")

                self.home_page.stat_labels[
                    "failed_tasks"
                ].setText("0")

                self.home_page.stat_labels[
                    "skipped_tasks"
                ].setText("0")

                self.header_status_label.setText(
                    "● Klasör seçilmedi"
                )

                return

            state_names = {
                "created": "Hazır",
                "running": "Çalışıyor",
                "paused": "Duraklatıldı",
                "stopped": "Durduruldu",
                "stopping": "Durduruluyor"
            }

            display_state = state_names.get(
                state,
                state
            )

            self.home_page.stat_labels[
                "engine_state"
            ].setText(display_state)

            self.home_page.stat_labels[
                "pending_tasks"
            ].setText(
                str(task_manager.get("pending_tasks", 0))
            )

            self.home_page.stat_labels[
                "completed_tasks"
            ].setText(
                str(task_manager.get("completed_tasks", 0))
            )

            self.home_page.stat_labels[
                "failed_tasks"
            ].setText(
                str(task_manager.get("failed_tasks", 0))
            )

            self.home_page.stat_labels[
                "skipped_tasks"
            ].setText(
                str(task_manager.get("skipped_tasks", 0))
            )

            self.header_status_label.setText(
                f"● Motor {display_state.lower()}"
            )

        except (
                ConnectionError,
                OSError,
                EOFError,
                RuntimeError
        ):

            self.header_status_label.setText(
                "● Bağlantı yok"
            )

            self.home_page.stat_labels[
                "engine_state"
            ].setText("Bağlantı yok")

    def pause_engine(self):

        try:
            response = self.engine_client.send_command(
                "pause"
            )

            if response.get("status") != "success":
                QMessageBox.warning(
                    self,
                    "Hata",
                    response.get(
                        "message",
                        "İşlem başarısız."
                    )
                )

            self.refresh_status()

        except Exception as error:
            QMessageBox.critical(
                self,
                "Hata",
                str(error)
            )

    def resume_engine(self):

        try:
            response = self.engine_client.send_command(
                "resume"
            )

            if response.get("status") != "success":
                QMessageBox.warning(
                    self,
                    "Hata",
                    response.get(
                        "message",
                        "İşlem başarısız."
                    )
                )

            self.refresh_status()

        except Exception as error:
            QMessageBox.critical(
                self,
                "Hata",
                str(error)
            )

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

        self.status_timer.stop()

        try:
            if not self.engine_client.connected:
                self.engine_client.connect()

            response = self.engine_client.send_command(
                "stop"
            )

            if response.get("status") == "success":

                self.refresh_status()

                QMessageBox.information(
                    self,
                    "Başarılı",
                    "Motor güvenli şekilde durduruldu."
                )

            else:
                QMessageBox.warning(
                    self,
                    "Durdurma Hatası",
                    response.get(
                        "message",
                        "Bilinmeyen hata."
                    )
                )

        except (
            ConnectionError,
            OSError,
            EOFError,
            RuntimeError
        ) as error:

            QMessageBox.critical(
                self,
                "Hata",
                str(error)
            )

        finally:
            self.status_timer.start(1000)

    def refresh_rules(self):

        try:
            self.ensure_engine_server()

            rules = self.engine_client.get_rules()

            self.rules_page.display_rules(rules)

        except (
            ConnectionError,
            OSError,
            EOFError,
            RuntimeError
        ) as error:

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

        layout.addWidget(QLabel("Kural Adı"))

        name_input = QLineEdit()
        name_input.setPlaceholderText(
            "Örn: Python Projeleri"
        )

        layout.addWidget(name_input)

        layout.addWidget(QLabel("Anahtar Kelimeler"))

        keywords_input = QLineEdit()
        keywords_input.setPlaceholderText(
            "python, py, script"
        )

        layout.addWidget(keywords_input)

        layout.addWidget(QLabel("Hedef Klasör"))

        target_input = QLineEdit()
        target_input.setPlaceholderText(
            "Örn: PythonProjeleri"
        )

        layout.addWidget(target_input)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Save |
            QDialogButtonBox.Cancel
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
            self.ensure_engine_server()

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
            QMessageBox.Yes |
            QMessageBox.No,
            QMessageBox.No
        )

        if answer != QMessageBox.Yes:
            return

        try:
            self.ensure_engine_server()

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

    def toggle_rule(self, rule_id, enabled):

        try:
            self.ensure_engine_server()

            self.engine_client.set_rule_enabled(
                rule_id,
                enabled
            )

            self.refresh_rules()

        except Exception as error:

            QMessageBox.warning(
                self,
                "Kural Güncelleme Hatası",
                str(error)
            )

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

            self.config[
                "startup_notice_acknowledged"
            ] = True

            save_config(self.config)

            self.settings_page.startup_info_button.hide()

            return True

        return False

    def enable_startup(self):

        if not self.config["startup_notice_acknowledged"]:

            if not self.config["startup_notice_shown"]:

                if not self.show_startup_notice():

                    self.settings_page.startup_switch.setChecked(
                        False
                    )

                    self.settings_page.update_startup_status(
                        False
                    )

                    return

            else:

                self.settings_page.startup_switch.setChecked(
                    False
                )

                self.settings_page.update_startup_status(
                    False
                )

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

            self.settings_page.update_startup_status(True)

            QMessageBox.information(
                self,
                "Otomatik Başlatma",
                "SmartFile Organizer Windows başlangıcına eklendi."
            )

        else:

            self.settings_page.startup_switch.setChecked(False)

            self.config["start_with_windows"] = False
            save_config(self.config)

            self.settings_page.update_startup_status(False)

            QMessageBox.warning(
                self,
                "İşlem Başarısız",
                "Windows başlangıç görevi oluşturulamadı.\n\n"
                f"Hata ayrıntısı:\n"
                f"{self.startup_manager.last_error}"
            )

    def disable_startup(self):

        if self.startup_manager.disable():

            self.config["start_with_windows"] = False
            save_config(self.config)

            self.settings_page.update_startup_status(False)

            QMessageBox.information(
                self,
                "Otomatik Başlatma",
                "SmartFile Organizer Windows başlangıcından kaldırıldı."
            )

        else:

            self.settings_page.startup_switch.setChecked(True)

            self.settings_page.update_startup_status(True)

            QMessageBox.warning(
                self,
                "İşlem Başarısız",
                "Windows başlangıç girdisi kaldırılamadı."
            )

    def closeEvent(self, event):

        self.status_timer.stop()

        try:
            self.engine_client.close()

        except (ConnectionError, OSError):
            pass

        event.accept()

    def ensure_engine_server(self):

        if self.engine_client.connected:
            return

        if not self.engine_launcher.is_running():

            if not self.engine_launcher.start():
                raise ConnectionError(
                    "EngineServer başlatılamadı."
                )

        self.engine_client.connect()


def main():

    app = QApplication(sys.argv)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
