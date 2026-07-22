from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT / "reports" / "TrafficVision_AI_Tasarim_Dokumani.docx"


def shade_cell(cell, fill: str) -> None:
    cell_properties = cell._tc.get_or_add_tcPr()
    shade = OxmlElement("w:shd")
    shade.set(qn("w:fill"), fill)
    cell_properties.append(shade)


def add_paragraph(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.first_line_indent = Inches(0.25)
    paragraph.paragraph_format.space_after = Pt(6)
    paragraph.paragraph_format.line_spacing = 1.15
    paragraph.add_run(text)


def add_bullets(doc: Document, items: list[str]) -> None:
    for item in items:
        paragraph = doc.add_paragraph(style="List Bullet")
        paragraph.paragraph_format.space_after = Pt(3)
        paragraph.add_run(item)


def add_numbered(doc: Document, items: list[str]) -> None:
    for item in items:
        paragraph = doc.add_paragraph(style="List Number")
        paragraph.paragraph_format.space_after = Pt(3)
        paragraph.add_run(item)


def add_table(doc: Document, headers: list[str], rows: list[list[object]]) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    for index, header in enumerate(headers):
        cell = table.rows[0].cells[index]
        cell.text = header
        shade_cell(cell, "D9EAD3")
        for paragraph in cell.paragraphs:
            for run in paragraph.runs:
                run.bold = True
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = str(value)
    doc.add_paragraph()


def add_code_block(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.left_indent = Inches(0.25)
    paragraph.paragraph_format.space_after = Pt(8)
    run = paragraph.add_run(text)
    run.font.name = "Consolas"
    run.font.size = Pt(9)


def add_image(doc: Document, relative_path: str, caption: str, width: float = 5.8) -> None:
    image_path = ROOT / relative_path
    if not image_path.exists():
        return
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    run.add_picture(str(image_path), width=Inches(width))
    caption_paragraph = doc.add_paragraph()
    caption_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption_run = caption_paragraph.add_run(caption)
    caption_run.italic = True


def configure_document(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = Inches(0.9)
    section.bottom_margin = Inches(0.8)
    section.left_margin = Inches(1.0)
    section.right_margin = Inches(1.0)

    styles = doc.styles
    styles["Normal"].font.name = "Times New Roman"
    styles["Normal"].font.size = Pt(12)
    for style_name in ["Heading 1", "Heading 2", "Heading 3"]:
        styles[style_name].font.name = "Times New Roman"
        styles[style_name].font.bold = True

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer_run = footer.add_run("TrafficVision AI Tasarım Dokümanı - Salam Aladas - 210404070")
    footer_run.font.size = Pt(9)


def add_cover(doc: Document) -> None:
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("TrafficVision AI\nSistem Tasarım Dokümanı")
    run.bold = True
    run.font.size = Pt(22)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.add_run("Video Tabanlı Normal / Anormal Trafik Davranışı Analiz Sistemi").italic = True

    doc.add_paragraph()
    info = doc.add_paragraph()
    info.alignment = WD_ALIGN_PARAGRAPH.CENTER
    info.add_run("Öğrenci: Salam Aladas\n")
    info.add_run("Öğrenci No: 210404070\n")
    info.add_run("Danışman: Senem Tanberk\n")
    info.add_run("Belge Türü: Tasarım Dokümanı\n")
    info.add_run("Tarih: 2026")
    doc.add_page_break()


def add_toc(doc: Document) -> None:
    doc.add_heading("İçindekiler", level=1)
    sections = [
        "Belge Amacı ve Kapsam",
        "Sistem Genel Tanımı",
        "Gereksinim Tasarımı",
        "Mimari Tasarım",
        "Modül Tasarımı",
        "Veri Tasarımı ve Veri Seti Yapısı",
        "Veritabanı Tasarımı",
        "Algoritma ve İş Akışı Tasarımı",
        "Arayüz Tasarımı",
        "Güvenlik ve Yetkilendirme Tasarımı",
        "Raporlama ve Dosya Çıktıları",
        "Dağıtım ve Çalıştırma Tasarımı",
        "Test ve Kabul Tasarımı",
        "Riskler, Sınırlılıklar ve Gelecek Tasarım Kararları",
        "Ekler",
    ]
    for index, section in enumerate(sections, start=1):
        doc.add_paragraph(f"{index}. {section}")
    doc.add_page_break()


def build_document() -> Document:
    doc = Document()
    configure_document(doc)
    add_cover(doc)
    add_toc(doc)

    doc.add_heading("Belge Amacı ve Kapsam", level=1)
    add_paragraph(
        doc,
        "Bu tasarım dokümanı, TrafficVision AI projesinin teknik tasarımını açıklamak için hazırlanmıştır. "
        "Belge; sistemin amaçlarını, mimari katmanlarını, modül sorumluluklarını, veri yapısını, veritabanı "
        "tasarımını, web arayüzünü, algoritma akışını, güvenlik kararlarını ve teslim edilecek çıktıların "
        "nasıl üretildiğini tanımlar.",
    )
    add_paragraph(
        doc,
        "TrafficVision AI, kayıtlı trafik videolarını analiz eden ve araç hareketlerini zaman boyunca takip "
        "ederek normal/anormal trafik davranışı kararı veren web tabanlı bir yapay zeka prototipidir. Sistem "
        "resmi trafik cezası veya hukuki ihlal kararı üretmez; insan incelemesi için potansiyel riskli davranış "
        "olaylarını işaretler.",
    )

    doc.add_heading("Sistem Genel Tanımı", level=1)
    add_paragraph(
        doc,
        "Sistem, kullanıcı tarafından seçilen veya veri seti metadata dosyasından okunan bir trafik videosunu "
        "OpenCV ile kare kare işler. Her karede YOLOv8 ile trafik nesneleri tespit edilir. Tespit edilen "
        "nesneler takip modülüne aktarılır ve her nesneye track ID atanır. Takip geçmişinden hız, durma süresi, "
        "yön değişimi, aktif track sayısı ve nesneler arası mesafe gibi zamansal özellikler çıkarılır.",
    )
    add_code_block(
        doc,
        "Traffic Video\n"
        "  -> YOLOv8 Detection\n"
        "  -> Object Tracking\n"
        "  -> Temporal Feature Extraction\n"
        "  -> Behavior Analysis\n"
        "  -> Normal / Anormal Classification\n"
        "  -> Evidence + Reports + SQLite + Dashboard",
    )
    add_table(
        doc,
        ["Sistem Bileşeni", "Açıklama"],
        [
            ["Video Analiz Motoru", "Videoyu kare kare işleyen ve tespit/takip/davranış analizi zincirini çalıştıran çekirdek katman."],
            ["Web Dashboard", "Kullanıcı girişini, analiz başlatmayı, olayları ve raporları sunan Flask arayüzü."],
            ["SQLite Veritabanı", "Kullanıcıları, analiz çalıştırmalarını, olayları, kanıtları ve raporları saklayan kalıcı veri katmanı."],
            ["Raporlama Katmanı", "HTML, PDF, CSV, JSON, analiz videosu ve kanıt görselleri üreten katman."],
        ],
    )

    doc.add_heading("Gereksinim Tasarımı", level=1)
    add_table(
        doc,
        ["ID", "Gereksinim", "Tasarım Karşılığı"],
        [
            ["FR-01", "Kullanıcı girişi", "Flask session ve SQLite kullanıcı tablosu ile login ekranı."],
            ["FR-02", "Rol bazlı erişim", "Admin ve Viewer rolleri; analiz başlatma yalnızca Admin için."],
            ["FR-08", "Nesne tespiti", "YOLOv8n modelini kullanan YOLODetector modülü."],
            ["FR-09", "Nesne takibi", "IoU ve merkez mesafesi kullanan SimpleIoUTracker."],
            ["FR-11", "Davranış analizi", "AnomalyDetector ile ani duruş, riskli yaklaşma, göreli hız ve ters yön olayları."],
            ["FR-13", "Kanıt üretimi", "Olay oluştuğunda işaretlenmiş frame'in outputs/*_events klasörüne yazılması."],
            ["FR-15", "Rapor üretimi", "HTML, PDF, CSV ve JSON rapor dosyalarının reports klasöründe oluşturulması."],
            ["FR-16", "Veritabanı kaydı", "analysis_runs, behavior_events, evidence_images ve reports tabloları."],
        ],
    )
    add_table(
        doc,
        ["NFR", "Gereksinim", "Tasarım Kararı"],
        [
            ["NFR-02", "Güvenlik", "Parolalar PBKDF2 + salt ile hashlenir; düz metin parola tutulmaz."],
            ["NFR-04", "Kullanılabilirlik", "Dashboard terminal çıktısına bağımlı olmadan anlaşılır özetler sunar."],
            ["NFR-05", "Güvenilirlik", "Sonuçlar hem dosya sistemine hem SQLite veritabanına kaydedilir."],
            ["NFR-06", "Bakım kolaylığı", "Kod detector, tracker, anomaly, reports, database ve web_app modüllerine ayrılmıştır."],
            ["NFR-09", "Açıklanabilirlik", "Her anormal olay zaman, track ID, açıklama, risk ve kanıt görseliyle kaydedilir."],
        ],
    )

    doc.add_heading("Mimari Tasarım", level=1)
    add_paragraph(
        doc,
        "TrafficVision AI katmanlı mimariyle tasarlanmıştır. Her katman belirli bir sorumluluğu üstlenir ve "
        "bir sonraki katmana anlamlı veri aktarır. Bu tasarım, sistemin test edilebilirliğini ve gelecekte "
        "DeepSORT, ByteTrack veya öğrenen zamansal modellerle genişletilebilirliğini artırır.",
    )
    add_code_block(
        doc,
        "+---------------------------------------------------------+\n"
        "| Web Dashboard Layer                                     |\n"
        "| Database Layer                                          |\n"
        "| Reporting Layer                                         |\n"
        "| Classification Layer                                    |\n"
        "| Behavior Analysis Layer                                 |\n"
        "| Temporal Feature Extraction Layer                       |\n"
        "| Tracking Layer                                          |\n"
        "| Detection Layer                                         |\n"
        "| Dataset Layer                                           |\n"
        "+---------------------------------------------------------+",
    )
    add_table(
        doc,
        ["Katman", "Sorumluluk", "Ana Dosyalar"],
        [
            ["Dataset", "Video ve metadata kaynaklarını sağlar.", "dataset/raw_videos, dataset/annotations"],
            ["Detection", "YOLOv8 ile trafik nesnelerini tespit eder.", "detector.py, config.py"],
            ["Tracking", "Nesneleri track ID ile kareler boyunca izler.", "tracker.py, geometry.py"],
            ["Temporal Features", "Hız, yön, durma ve mesafe bilgilerini çıkarır.", "anomaly.py, congestion.py"],
            ["Classification", "Normal/Anormal kararını ve gerekçesini üretir.", "cli.py, database.py"],
            ["Reporting", "HTML/PDF/CSV/JSON/video/evidence çıktılarını üretir.", "reports.py, drawing.py"],
            ["Dashboard", "Kullanıcı arayüzünü ve analiz geçmişini sunar.", "web_app.py"],
        ],
    )

    doc.add_heading("Modül Tasarımı", level=1)
    add_table(
        doc,
        ["Modül", "Girdi", "İşlem", "Çıktı"],
        [
            ["YOLODetector", "Video frame", "YOLOv8 prediction ve sınıf filtreleme", "Detection listesi"],
            ["SimpleIoUTracker", "Detection listesi", "IoU + merkez mesafesi eşleştirme", "Track listesi"],
            ["LineCounter", "Track listesi", "Sanal çizgi geçiş kontrolü", "Sınıfa göre sayım"],
            ["CongestionAnalyzer", "Track listesi", "Aktif track sayısı + hız ortalaması", "Yoğunluk seviyesi"],
            ["AnomalyDetector", "Track geçmişi", "Zamansal davranış kuralları", "TrafficEvent listesi"],
            ["TrafficVideoAnalyzer", "Video path", "Tüm pipeline yürütme", "AnalysisResult"],
            ["TrafficDatabase", "AnalysisResult", "SQLite kayıt ve sorgu", "Analiz, olay ve rapor kayıtları"],
        ],
    )

    doc.add_heading("Veri Tasarımı ve Veri Seti Yapısı", level=1)
    add_paragraph(
        doc,
        "Veri tasarımı üç temel kaynağa dayanır: video dosyaları, metadata CSV dosyaları ve analiz sonucunda "
        "üretilen rapor/kanıt dosyaları. Metadata dosyaları her video için etiket, senaryo, kaynak, açıklama, "
        "frame sınırı ve ters yön kalibrasyonu gibi bilgileri taşır.",
    )
    add_table(
        doc,
        ["Veri Türü", "Konum", "Açıklama"],
        [
            ["Ham videolar", "dataset/raw_videos/", "Analiz edilen kayıtlı trafik videoları."],
            ["Final metadata", "dataset/annotations/final_defense_dota_cadp_14_metadata.csv", "Final savunma alt kümesi ve video rolleri."],
            ["Working metadata", "dataset/annotations/dataset_metadata.csv", "Genişletilmiş çalışma/demo veri seti."],
            ["Hazır veri seti", "dataset/ready_traffic_dataset/", "Normal/anormal klasör yapısına ayrılmış dataset."],
            ["Analiz çıktıları", "outputs/", "İşaretlenmiş video, preview ve kanıt görselleri."],
            ["Raporlar", "reports/", "HTML, PDF, CSV, JSON ve dataset summary dosyaları."],
        ],
    )

    doc.add_heading("Veritabanı Tasarımı", level=1)
    add_paragraph(
        doc,
        "Veritabanı SQLite ile tasarlanmıştır. Dosya tabanlı SQLite seçimi, bitirme projesi prototipinin "
        "yerel Windows ortamında kurulumsuz ve taşınabilir çalışmasına olanak verir. Veritabanı tasarımında "
        "analiz çalışması merkezi nesne olarak alınmış; olaylar, kanıt görselleri ve raporlar bu çalışmaya "
        "bağlanmıştır.",
    )
    add_table(
        doc,
        ["Tablo", "Amaç", "Önemli Alanlar"],
        [
            ["users", "Kullanıcı ve rol bilgisi", "username, display_name, password_hash, role"],
            ["login_events", "Giriş denemeleri", "username, success, created_at"],
            ["videos", "Video metadata kaydı", "video_name, source_video, label, scenario, source"],
            ["analysis_runs", "Analiz çalışması özeti", "behavior_classification, total_count, event_count, reports"],
            ["detected_objects", "Sınıfa göre sayım", "analysis_run_id, class_name, object_count"],
            ["behavior_events", "Zamansal olaylar", "event_type, track_id, time_seconds, risk_level, evidence_image"],
            ["evidence_images", "Kanıt görselleri", "image_path, caption"],
            ["reports", "Rapor dosyaları", "report_type, report_path"],
        ],
    )
    add_code_block(
        doc,
        "users 1--N analysis_runs\n"
        "videos 1--N analysis_runs\n"
        "analysis_runs 1--N detected_objects\n"
        "analysis_runs 1--N behavior_events\n"
        "behavior_events 1--N evidence_images\n"
        "analysis_runs 1--N reports",
    )

    doc.add_heading("Algoritma ve İş Akışı Tasarımı", level=1)
    add_numbered(
        doc,
        [
            "Kullanıcı dataset videosu seçer veya video yükler.",
            "TrafficVideoAnalyzer videoyu OpenCV ile açar.",
            "Her frame için YOLOv8 trafik nesnelerini tespit eder.",
            "Tracker tespitleri mevcut track ID'lerle eşleştirir.",
            "Sayaç ve yoğunluk modülleri aktif track listesini analiz eder.",
            "AnomalyDetector zamansal kuralları değerlendirir.",
            "Yeni olay oluşursa evidence image kaydedilir.",
            "İşaretlenmiş frame çıktı videosuna yazılır.",
            "Analiz sonunda JSON, CSV, PDF ve HTML raporları oluşturulur.",
            "Sonuçlar SQLite veritabanına kaydedilir ve dashboard'da gösterilir.",
        ],
    )
    add_table(
        doc,
        ["Davranış", "Tasarım Mantığı", "Risk Çıktısı"],
        [
            ["Sudden stop", "Düşük hızın belirli kare sayısı boyunca devam etmesi ve öncesinde hareket bulunması.", "Duruş süresi, önceki hız, risk skoru"],
            ["Relative high-speed", "Track hızının sahne referans hızına göre belirgin yüksek olması.", "Hız, referans hız, eşik ve risk skoru"],
            ["Near collision / risky approach", "İki track arasındaki mesafenin pencere içinde hızlı kapanması.", "Track çifti, önceki/güncel mesafe, kanıt karesi"],
            ["Wrong-way movement", "Kalibre edilmiş beklenen yöne ters yer değiştirme.", "Yön açıklaması ve displacement"],
            ["Congestion", "Aktif track sayısı ve ortalama hızın birlikte değerlendirilmesi.", "Hafif, orta veya yoğun trafik"],
        ],
    )

    doc.add_heading("Arayüz Tasarımı", level=1)
    add_paragraph(
        doc,
        "Web arayüzü, sonuçların terminale ihtiyaç duymadan incelenebilmesi için tasarlanmıştır. Arayüzde "
        "sol navigasyon, rol bazlı aksiyonlar, analiz kartları, olay listeleri, kanıt galerileri ve rapor "
        "bağlantıları bulunur. Tasarımın amacı, jüri veya kullanıcı tarafından sistemin veri seti, analiz "
        "sonuçları ve kanıtları hızlıca anlaşılabilir hale getirmektir.",
    )
    add_table(
        doc,
        ["Ekran", "Kullanıcı", "İşlev"],
        [
            ["Login", "Admin / Viewer", "Kullanıcı adı ve şifre ile sisteme giriş."],
            ["Dashboard", "Admin / Viewer", "Toplam analiz, olay, normal/anormal ve son risk özeti."],
            ["New Analysis", "Admin", "Video seçimi, upload, confidence, max frames ve yön ayarı."],
            ["Analysis Detail", "Admin / Viewer", "Karar, gerekçe, video, timeline ve kanıtlar."],
            ["Events", "Admin / Viewer", "Olay tipi, zaman, track ID, risk ve evidence linki."],
            ["Reports", "Admin / Viewer", "HTML/PDF/CSV/JSON rapor bağlantıları."],
            ["Dataset", "Admin / Viewer", "Video metadata ve final subset bilgileri."],
        ],
    )
    add_image(doc, "outputs/cadp_accident_01_preview.jpg", "Arayüz ve raporlarda kullanılan analiz önizleme görseli.")

    doc.add_heading("Güvenlik ve Yetkilendirme Tasarımı", level=1)
    add_paragraph(
        doc,
        "Sistemde rol bazlı erişim uygulanmıştır. Admin kullanıcı yeni analiz çalıştırabilir ve video seçebilir. "
        "Viewer kullanıcı analiz sonuçlarını, olayları, dataset sayfasını ve raporları görüntüleyebilir; ancak "
        "yeni analiz başlatamaz. Bu ayrım, demo ve teslim ortamında yanlışlıkla yeni analiz çalıştırılmasını "
        "engeller.",
    )
    add_bullets(
        doc,
        [
            "Parolalar düz metin olarak tutulmaz; PBKDF2 SHA-256 ve salt kullanılır.",
            "Dosya erişimlerinde proje klasörü dışına çıkmayı engelleyen safe_project_path kontrolü kullanılır.",
            "Upload edilen video uzantıları mp4, avi, mov ve mkv ile sınırlandırılır.",
            "Admin-only route'lar admin_required dekoratörüyle korunur.",
        ],
    )

    doc.add_heading("Raporlama ve Dosya Çıktıları", level=1)
    add_table(
        doc,
        ["Çıktı", "Konum", "Tasarım Amacı"],
        [
            ["Analyzed video", "outputs/*_analyzed.mp4", "Analizin görsel olarak tekrar izlenmesi."],
            ["Preview image", "outputs/*_preview.jpg", "Dashboard ve rapor için hızlı görsel özet."],
            ["Evidence images", "outputs/*_events/*.jpg", "Olay anındaki kanıt karesi."],
            ["HTML report", "reports/*_dashboard.html", "Tarayıcıda açılabilir detay rapor."],
            ["PDF report", "reports/*_report.pdf", "Teslim edilebilir sabit rapor çıktısı."],
            ["CSV report", "reports/*_report.csv", "Tablo tabanlı veri inceleme."],
            ["JSON report", "reports/*_report.json", "Makine tarafından okunabilir detaylı çıktı."],
            ["Dataset dashboard", "reports/dataset_dashboard.html", "Tüm video sonuçlarının karşılaştırmalı paneli."],
        ],
    )

    doc.add_heading("Dağıtım ve Çalıştırma Tasarımı", level=1)
    add_paragraph(
        doc,
        "Prototip yerel Windows makinede çalışacak şekilde tasarlanmıştır. Python paketleri requirements.txt "
        "ile kurulabilir. Komut satırı, masaüstü arayüzü ve web arayüzü için ayrı giriş noktaları bulunur.",
    )
    add_code_block(
        doc,
        "python -m venv .venv\n"
        ".venv\\Scripts\\activate\n"
        "pip install -r requirements.txt\n"
        "pip install -e .\n\n"
        "python main.py --video videos\\traffic_sample.mp4 --max-frames 300\n"
        "python main.py --dataset dataset\\annotations\\dataset_metadata.csv\n"
        "python -m traffic_ai.web_app",
    )
    add_table(
        doc,
        ["Bileşen", "Yerel Konum / Port"],
        [
            ["Web uygulaması", "http://127.0.0.1:8501"],
            ["Veritabanı", "database/trafficvision.db"],
            ["Model", "yolov8n.pt"],
            ["Raw videos", "dataset/raw_videos/"],
            ["Outputs", "outputs/"],
            ["Reports", "reports/"],
        ],
    )

    doc.add_heading("Test ve Kabul Tasarımı", level=1)
    add_table(
        doc,
        ["Test Alanı", "Beklenen Sonuç"],
        [
            ["Login testi", "Admin ve Viewer doğru şifreyle giriş yapar; yanlış şifre reddedilir."],
            ["Rol testi", "Viewer yeni analiz çalıştıramaz; Admin çalıştırabilir."],
            ["Video analiz testi", "Seçilen video için analyzed video, preview ve raporlar oluşur."],
            ["Olay testi", "Anormal videolarda event ve evidence image oluşur."],
            ["Normal video testi", "Normal baseline videolarda riskli olay üretilmemesi beklenir."],
            ["Rapor testi", "HTML, PDF, CSV ve JSON dosyaları reports klasöründe oluşur."],
            ["Veritabanı testi", "analysis_runs, behavior_events ve reports tablolarında kayıt oluşur."],
        ],
    )

    doc.add_heading("Riskler, Sınırlılıklar ve Gelecek Tasarım Kararları", level=1)
    add_bullets(
        doc,
        [
            "Hız ölçümü piksel/kare tabanlıdır; gerçek dünya km/h ölçümü değildir.",
            "Ters yön tespiti kamera ve şerit yönü kalibrasyonu gerektirir.",
            "Basit takip algoritması yoğun sahnelerde ID değişimi yaşayabilir.",
            "Kural tabanlı eşikler sahneye duyarlıdır; büyük veri setiyle kalibrasyon gerektirir.",
            "Gelecek sürümde DeepSORT veya ByteTrack ile takip kararlılığı artırılabilir.",
            "LSTM veya Transformer tabanlı temporal model ile öğrenen davranış sınıflandırması eklenebilir.",
            "DoTA ve CADP üzerinde daha büyük ve dengeli nicel değerlendirme yapılabilir.",
        ],
    )

    doc.add_heading("Ekler", level=1)
    add_paragraph(doc, "Ek-1: Proje dosya yapısı özeti.")
    add_code_block(
        doc,
        "src/traffic_ai/        -> uygulama kaynak kodu\n"
        "dataset/               -> video ve metadata dosyaları\n"
        "outputs/               -> analiz videoları ve kanıt görselleri\n"
        "reports/               -> HTML/PDF/CSV/JSON raporlar\n"
        "database/              -> SQLite veritabanı\n"
        "scripts/               -> dataset ve doküman üretim yardımcıları",
    )
    add_paragraph(doc, "Ek-2: Tasarım dokümanında kullanılan ana kaynak dosyalar.")
    add_bullets(
        doc,
        [
            "REQUIREMENT_SPECIFICATION.md",
            "ARCHITECTURE_AND_FLOW_DIAGRAMS.md",
            "UML_DIAGRAMS.md",
            "WEB_BASED_TRAFFIC_BEHAVIOR_SYSTEM_SPEC.md",
            "src/traffic_ai/config.py",
            "src/traffic_ai/video_processor.py",
            "src/traffic_ai/database.py",
            "src/traffic_ai/web_app.py",
        ],
    )

    return doc


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc = build_document()
    doc.save(OUTPUT_PATH)
    print(OUTPUT_PATH)


if __name__ == "__main__":
    main()
