
APP_STYLE = """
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

    /* Genel buton */

    QPushButton {
        padding: 10px 18px;
        border-radius: 8px;
        font-weight: bold;
    }

    /* Ana buton */

    QPushButton#primary_button {
        background-color: #8057D8;
        color: white;
        border: none;
    }

    QPushButton#primary_button:hover {
        background-color: #9672E8;
    }

    /* İkincil buton */

    QPushButton#secondary_button {
        background-color: #393251;
        color: #EDE7FA;
        border: 1px solid #51446F;
    }

    QPushButton#secondary_button:hover {
        background-color: #4A3C68;
    }

    /* Geri alma butonu */

    QPushButton#rollback_button {
        background-color: #6845B5;
        color: white;
        border: 1px solid #9875E5;
        border-radius: 7px;
        padding: 7px 12px;
        font-weight: bold;
    }

    QPushButton#rollback_button:hover {
        background-color: #8057D8;
        border: 1px solid #B69AFF;
    }

    QPushButton#rollback_button:pressed {
        background-color: #50348F;
    }

    QPushButton#rollback_button:disabled {
        background-color: #393251;
        color: #817993;
        border: 1px solid #51446F;
    }

    /* Navigasyon butonları */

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

    /* Tablolar */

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
"""
