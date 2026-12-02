
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QLabel,
    QCheckBox,
    QPushButton
)


class StartupNoticeDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Otomatik Başlatma Hakkında")
        self.setFixedSize(480, 300)

        layout = QVBoxLayout(self)
        layout.setSpacing(15)

        title = QLabel("Windows ile Otomatik Başlatma")
        title.setObjectName("section_title")

        description = QLabel(
            "Bu özellik etkinleştirildiğinde SmartFile Organizer "
            "Windows oturumu açıldığında otomatik olarak başlatılır.\n\n"
            "• Motor, kullanıcı oturum açtığında çalışmaya başlar.\n"
            "• Uygulamanın arayüzünü kapatsanız bile motor çalışmaya "
            "devam eder.\n"
            "• Bu özellik Windows Görev Zamanlayıcısı üzerinden "
            "yönetilir.\n"
            "• İstediğiniz zaman Ayarlar bölümünden kapatabilirsiniz.\n\n"
            "Otomatik başlatma varsayılan olarak kapalıdır."
        )
        description.setWordWrap(True)

        self.acknowledgement = QCheckBox(
            "Okudum, anladım."
        )

        self.confirm_button = QPushButton("Devam Et")
        self.confirm_button.setObjectName("primary_button")
        self.confirm_button.setEnabled(False)

        self.acknowledgement.stateChanged.connect(
            self.update_confirm_button
        )

        self.confirm_button.clicked.connect(
            self.accept
        )

        layout.addWidget(title)
        layout.addWidget(description)
        layout.addWidget(self.acknowledgement)
        layout.addWidget(self.confirm_button)

    def update_confirm_button(self, state):
        self.confirm_button.setEnabled(
            self.acknowledgement.isChecked()
        )
