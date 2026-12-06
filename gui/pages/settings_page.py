from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton
)

from gui.components.animated_switch import AnimatedSwitch


class SettingsPage(QWidget):

    startup_toggle_requested = Signal(bool)
    startup_info_requested = Signal()

    def __init__(self, startup_enabled, notice_acknowledged):
        super().__init__()

        self.create_ui(
            startup_enabled,
            notice_acknowledged
        )

    def create_ui(self, startup_enabled, notice_acknowledged):

        layout = QVBoxLayout(self)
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

        switch_label = QLabel("Windows ile otomatik başlat")
        switch_label.setObjectName("description")

        self.startup_switch = AnimatedSwitch(
            checked=startup_enabled
        )

        self.startup_switch.toggled.connect(
            self.startup_toggle_requested.emit
        )

        switch_layout.addWidget(switch_label)
        switch_layout.addStretch()
        switch_layout.addWidget(self.startup_switch)

        self.startup_status_label = QLabel()
        self.startup_status_label.setObjectName("description")

        self.update_startup_status(startup_enabled)

        self.startup_info_button = QPushButton(
            "Otomatik başlatma hakkında bilgi"
        )
        self.startup_info_button.setObjectName("secondary_button")

        self.startup_info_button.clicked.connect(
            self.startup_info_requested.emit
        )

        if notice_acknowledged:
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

    def update_startup_status(self, enabled):

        if enabled:
            self.startup_status_label.setText(
                "Durum: Windows başlangıcında etkin"
            )
        else:
            self.startup_status_label.setText(
                "Durum: Otomatik başlatma kapalı"
            )