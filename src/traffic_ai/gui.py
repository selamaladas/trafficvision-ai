import os
import sys
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QDoubleSpinBox,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from traffic_ai.database import TrafficDatabase
from traffic_ai.config import AnalyzerConfig
from traffic_ai.video_processor import TrafficVideoAnalyzer


EVENT_LABELS = {
    "Wrong-way movement": "Potansiyel ters yön davranışı",
    "Sudden stop": "Potansiyel ani duruş davranışı",
    "Relative high-speed movement": "Potansiyel göreli yüksek hız davranışı",
}

CONGESTION_LABELS = {
    "Unknown": "Bilinmiyor",
    "Light traffic": "Hafif trafik",
    "Moderate congestion": "Orta yoğunluk",
    "Heavy congestion": "Yoğun trafik",
}


def display_event_type(event_type: str) -> str:
    return EVENT_LABELS.get(event_type, event_type)


def display_congestion(level: str) -> str:
    return CONGESTION_LABELS.get(level, level)


class AnalyzerWorker(QThread):
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        video_path: Path,
        line_y: int | None,
        max_frames: int | None,
        confidence: float,
        min_track_hits: int,
    ) -> None:
        super().__init__()
        self.video_path = video_path
        self.line_y = line_y
        self.max_frames = max_frames
        self.confidence = confidence
        self.min_track_hits = min_track_hits

    def run(self) -> None:
        try:
            config = AnalyzerConfig(
                confidence=self.confidence,
                min_track_hits=self.min_track_hits,
                min_count_track_hits=max(self.min_track_hits + 1, 4),
            )
            analyzer = TrafficVideoAnalyzer(config)
            result = analyzer.analyze(self.video_path, line_y=self.line_y, max_frames=self.max_frames)
            self.finished_ok.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class LoginDialog(QDialog):
    def __init__(self, database: TrafficDatabase) -> None:
        super().__init__()
        self.database = database
        self.authenticated_user: dict | None = None
        self.setWindowTitle("TrafficVision AI Login")
        self.setFixedWidth(430)

        title = QLabel("TrafficVision AI")
        title.setObjectName("loginTitle")
        subtitle = QLabel("Graduation project access portal")
        subtitle.setObjectName("loginSubtitle")

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Username")
        self.username_input.setText("admin")

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Password")
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setText("admin123")
        self.password_input.returnPressed.connect(self.login)

        self.display_name_input = QLineEdit()
        self.display_name_input.setPlaceholderText("Display name for new accounts")

        self.status_label = QLabel("Default account: admin / admin123")
        self.status_label.setObjectName("loginStatus")

        login_button = QPushButton("Login")
        login_button.setObjectName("primaryButton")
        login_button.clicked.connect(self.login)

        create_button = QPushButton("Create Account")
        create_button.clicked.connect(self.create_account)

        form = QFormLayout()
        form.addRow("Username", self.username_input)
        form.addRow("Password", self.password_input)
        form.addRow("Display name", self.display_name_input)

        buttons = QHBoxLayout()
        buttons.addWidget(login_button)
        buttons.addWidget(create_button)

        layout = QVBoxLayout()
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(8)
        layout.addLayout(form)
        layout.addWidget(self.status_label)
        layout.addLayout(buttons)
        self.setLayout(layout)

    def login(self) -> None:
        user = self.database.authenticate(self.username_input.text(), self.password_input.text())
        if user is None:
            self.status_label.setText("Invalid username or password.")
            self.password_input.selectAll()
            return
        self.authenticated_user = user
        self.accept()

    def create_account(self) -> None:
        try:
            self.database.create_user(
                self.username_input.text(),
                self.password_input.text(),
                self.display_name_input.text(),
            )
        except ValueError as exc:
            self.status_label.setText(str(exc))
            return
        except Exception as exc:
            self.status_label.setText(f"Account could not be created: {exc}")
            return
        self.status_label.setText("Account created. You can log in now.")


class TrafficAnalyzerWindow(QMainWindow):
    def __init__(self, database: TrafficDatabase, user: dict) -> None:
        super().__init__()
        self.setWindowTitle("TrafficVision AI")
        self.resize(900, 560)
        self.database = database
        self.user = user
        self.video_path: Path | None = None
        self.worker: AnalyzerWorker | None = None
        self.latest_result = None

        user_label = QLabel(f"Logged in as {self.user['display_name']} | Database: {self.database.path}")
        user_label.setObjectName("userLabel")
        self.path_label = QLabel("Video seçilmedi")
        self.status_label = QLabel("Hazır")
        self.results = QTextEdit()
        self.results.setReadOnly(True)
        self.history = QTextEdit()
        self.history.setReadOnly(True)
        self.history.setMaximumHeight(120)

        load_button = QPushButton("Video Yükle")
        load_button.clicked.connect(self.choose_video)
        demo_button = QPushButton("Demo Videosunu Kullan")
        demo_button.clicked.connect(self.use_demo_video)
        self.analyze_button = QPushButton("Analizi Başlat")
        self.analyze_button.clicked.connect(self.start_analysis)
        self.analyze_button.setEnabled(False)
        self.open_video_button = QPushButton("Analiz Videosunu Aç")
        self.open_video_button.clicked.connect(self.open_analyzed_video)
        self.open_video_button.setEnabled(False)
        self.open_dashboard_button = QPushButton("Gösterge Panelini Aç")
        self.open_dashboard_button.clicked.connect(self.open_dashboard)
        self.open_dashboard_button.setEnabled(False)
        self.open_folder_button = QPushButton("Çıktı Klasörünü Aç")
        self.open_folder_button.clicked.connect(self.open_output_folder)
        self.open_folder_button.setEnabled(False)

        self.line_y_input = QSpinBox()
        self.line_y_input.setRange(0, 10000)
        self.line_y_input.setValue(420)
        self.line_y_input.setSuffix(" px")
        self.max_frames_input = QSpinBox()
        self.max_frames_input.setRange(0, 100000)
        self.max_frames_input.setSpecialValueText("Tüm video")
        self.max_frames_input.setValue(0)
        self.confidence_input = QDoubleSpinBox()
        self.confidence_input.setRange(0.10, 0.90)
        self.confidence_input.setSingleStep(0.05)
        self.confidence_input.setDecimals(2)
        self.confidence_input.setValue(0.40)
        self.min_track_hits_input = QSpinBox()
        self.min_track_hits_input.setRange(1, 12)
        self.min_track_hits_input.setValue(3)

        options = QFormLayout()
        options.addRow("Sayım çizgisi Y (0 = otomatik)", self.line_y_input)
        options.addRow("Maksimum kare", self.max_frames_input)
        options.addRow("Algılama güven eşiği", self.confidence_input)
        options.addRow("Minimum takip doğrulaması", self.min_track_hits_input)

        buttons = QHBoxLayout()
        buttons.addWidget(load_button)
        buttons.addWidget(demo_button)
        buttons.addWidget(self.analyze_button)

        output_buttons = QHBoxLayout()
        output_buttons.addWidget(self.open_video_button)
        output_buttons.addWidget(self.open_dashboard_button)
        output_buttons.addWidget(self.open_folder_button)

        layout = QVBoxLayout()
        layout.addWidget(user_label)
        layout.addWidget(self.path_label)
        layout.addLayout(buttons)
        layout.addLayout(options)
        layout.addWidget(self.status_label)
        layout.addWidget(self.results)
        layout.addWidget(QLabel("Recent database records"))
        layout.addWidget(self.history)
        layout.addLayout(output_buttons)

        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)
        self.refresh_history()

    def choose_video(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Trafik videosu seç",
            "",
            "Videolar (*.mp4 *.avi *.mov *.mkv);;Tüm Dosyalar (*)",
        )
        if not file_path:
            return
        self.video_path = Path(file_path)
        self.path_label.setText(str(self.video_path))
        self.analyze_button.setEnabled(True)
        self._set_output_buttons_enabled(False)
        self.results.clear()

    def use_demo_video(self) -> None:
        demo_path = Path("videos") / "traffic_sample.mp4"
        if not demo_path.exists():
            QMessageBox.warning(self, "Demo videosu eksik", f"Bulunamadı: {demo_path}")
            return
        self.video_path = demo_path
        self.path_label.setText(str(self.video_path))
        self.analyze_button.setEnabled(True)
        self._set_output_buttons_enabled(False)
        self.results.clear()

    def start_analysis(self) -> None:
        if self.video_path is None:
            return
        self.analyze_button.setEnabled(False)
        self._set_output_buttons_enabled(False)
        self.status_label.setText("Analiz ediliyor...")
        line_y = self.line_y_input.value() or None
        max_frames = self.max_frames_input.value() or None
        self.worker = AnalyzerWorker(
            self.video_path,
            line_y,
            max_frames,
            self.confidence_input.value(),
            self.min_track_hits_input.value(),
        )
        self.worker.finished_ok.connect(self.show_result)
        self.worker.failed.connect(self.show_error)
        self.worker.start()

    def show_result(self, result) -> None:
        self.latest_result = result
        database_record_id = self.database.record_analysis_result(
            self.user["id"],
            result,
            self.video_path or result.video_name,
        )
        self.status_label.setText("Analiz tamamlandı")
        self.analyze_button.setEnabled(True)
        self._set_output_buttons_enabled(True)
        events = "\n".join(
            f"- {display_event_type(event.event_type)} | ID {event.track_id} | saniye {event.time_seconds:.2f}"
            for event in result.events
        ) or "Olay yok"
        self.results.setPlainText(
            "\n".join(
                [
                    f"Video adı: {result.video_name}",
                    f"Süre: {result.duration_seconds:.2f} saniye",
                    f"Toplam araç sayısı: {result.total_count}",
                    f"Türe göre sayım: {result.counts}",
                    f"Trafik durumu: {display_congestion(result.congestion_level)}",
                    f"Potansiyel davranış olayları: {len(result.events)}",
                    f"İşleme FPS: {result.average_processing_fps:.2f}",
                    f"Analiz videosu: {result.output_video}",
                    f"JSON raporu: {result.json_report}",
                    f"CSV raporu: {result.csv_report}",
                    f"HTML raporu: {result.html_report}",
                    f"Veritabanı kayıt ID: {database_record_id}",
                    "Potansiyel davranış olay günlüğü:",
                    events,
                ]
            )
        )
        self.refresh_history()

    def show_error(self, message: str) -> None:
        self.status_label.setText("Analiz başarısız")
        self.analyze_button.setEnabled(True)
        self._set_output_buttons_enabled(False)
        QMessageBox.critical(self, "Hata", message)

    def open_analyzed_video(self) -> None:
        if self.latest_result is not None:
            self._open_path(Path(self.latest_result.output_video))

    def open_dashboard(self) -> None:
        if self.latest_result is not None:
            self._open_path(Path(self.latest_result.html_report))

    def open_output_folder(self) -> None:
        if self.latest_result is not None:
            self._open_path(Path(self.latest_result.output_video).parent)

    def _set_output_buttons_enabled(self, enabled: bool) -> None:
        self.open_video_button.setEnabled(enabled)
        self.open_dashboard_button.setEnabled(enabled)
        self.open_folder_button.setEnabled(enabled)

    def _open_path(self, path: Path) -> None:
        try:
            os.startfile(path.resolve())
        except OSError as exc:
            QMessageBox.warning(self, "Açma işlemi başarısız", str(exc))

    def refresh_history(self) -> None:
        rows = self.database.latest_analysis_runs(limit=5)
        if not rows:
            self.history.setPlainText("No analysis records yet.")
            return
        lines = [
            f"#{row['id']} | {row['video_name']} | vehicles: {row['total_count']} | "
            f"events: {row['event_count']} | {row['congestion_level']}"
            for row in rows
        ]
        self.history.setPlainText("\n".join(lines))


APP_STYLESHEET = """
QWidget {
    font-family: Segoe UI, Arial;
    font-size: 13px;
    color: #17201d;
}
QDialog, QMainWindow {
    background: #f4f6f3;
}
QLabel#loginTitle {
    font-size: 30px;
    font-weight: 800;
    color: #101815;
}
QLabel#loginSubtitle, QLabel#loginStatus, QLabel#userLabel {
    color: #626d68;
}
QLineEdit, QSpinBox, QTextEdit {
    background: #ffffff;
    border: 1px solid #dfe6df;
    border-radius: 7px;
    padding: 8px;
}
QPushButton {
    background: #f8faf8;
    border: 1px solid #d1dbd4;
    border-radius: 7px;
    padding: 9px 12px;
    font-weight: 700;
}
QPushButton:hover {
    background: #eef4f1;
}
QPushButton#primaryButton, QPushButton:default {
    background: #0d7f73;
    border-color: #0d7f73;
    color: white;
}
QPushButton:disabled {
    color: #9aa39f;
    background: #eef1ed;
}
"""


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(APP_STYLESHEET)
    database = TrafficDatabase()
    login_dialog = LoginDialog(database)
    if login_dialog.exec() != QDialog.Accepted or login_dialog.authenticated_user is None:
        sys.exit(0)
    window = TrafficAnalyzerWindow(database, login_dialog.authenticated_user)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
