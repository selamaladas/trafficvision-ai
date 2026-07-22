from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


ROOT = Path(__file__).resolve().parents[1]
SUMMARY_PATH = ROOT / "reports" / "dataset_summary.csv"
FINAL_METADATA_PATH = ROOT / "dataset" / "annotations" / "final_defense_dota_cadp_14_metadata.csv"
WORKING_METADATA_PATH = ROOT / "dataset" / "annotations" / "dataset_metadata.csv"
READY_MANIFEST_PATH = ROOT / "dataset" / "ready_traffic_dataset" / "dataset_manifest.json"
OUTPUT_PATH = ROOT / "reports" / "TrafficVision_AI_Bitirme_Projesi_Final_Raporu.docx"


def add_paragraph(doc: Document, text: str, bold_prefix: str | None = None) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.first_line_indent = Inches(0.25)
    paragraph.paragraph_format.space_after = Pt(6)
    paragraph.paragraph_format.line_spacing = 1.15
    if bold_prefix and text.startswith(bold_prefix):
        run = paragraph.add_run(bold_prefix)
        run.bold = True
        paragraph.add_run(text[len(bold_prefix) :])
    else:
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
        for paragraph in cell.paragraphs:
            for run in paragraph.runs:
                run.bold = True
        shade_cell(cell, "D9EAD3")
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = str(value)
    doc.add_paragraph()


def shade_cell(cell, fill: str) -> None:
    cell_properties = cell._tc.get_or_add_tcPr()
    shade = OxmlElement("w:shd")
    shade.set(qn("w:fill"), fill)
    cell_properties.append(shade)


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


def add_image_grid(doc: Document, figures: list[tuple[str, str]], width: float = 2.95) -> None:
    available = [(path, caption) for path, caption in figures if (ROOT / path).exists()]
    if not available:
        return
    table = doc.add_table(rows=0, cols=2)
    table.style = "Table Grid"
    for index in range(0, len(available), 2):
        image_row = table.add_row().cells
        caption_row = table.add_row().cells
        for col, item in enumerate(available[index : index + 2]):
            path, caption = item
            paragraph = image_row[col].paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = paragraph.add_run()
            run.add_picture(str(ROOT / path), width=Inches(width))
            caption_paragraph = caption_row[col].paragraphs[0]
            caption_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            caption_run = caption_paragraph.add_run(caption)
            caption_run.italic = True
            caption_run.font.size = Pt(9)
    doc.add_paragraph()


def read_summary() -> list[dict[str, str]]:
    if not SUMMARY_PATH.exists():
        return []
    with SUMMARY_PATH.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def read_csv_file(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def read_manifest(path: Path) -> dict[str, object]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def summary_stats(rows: list[dict[str, str]]) -> dict[str, object]:
    total_videos = len(rows)
    total_objects = sum(int(row.get("total_count") or 0) for row in rows)
    total_events = sum(int(row.get("behavior_events") or 0) for row in rows)
    normal_count = sum(1 for row in rows if row.get("behavior_classification") == "Normal")
    anormal_count = sum(1 for row in rows if row.get("behavior_classification") == "Anormal")
    label_counts = Counter(row.get("label", "") for row in rows)
    scenario_counts = Counter(row.get("scenario", "") for row in rows)
    congestion_counts = Counter(row.get("congestion_level", "") for row in rows)
    return {
        "total_videos": total_videos,
        "total_objects": total_objects,
        "total_events": total_events,
        "normal_count": normal_count,
        "anormal_count": anormal_count,
        "label_counts": label_counts,
        "scenario_counts": scenario_counts,
        "congestion_counts": congestion_counts,
    }


def configure_document(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = Inches(0.9)
    section.bottom_margin = Inches(0.8)
    section.left_margin = Inches(1.0)
    section.right_margin = Inches(1.0)

    styles = doc.styles
    styles["Normal"].font.name = "Times New Roman"
    styles["Normal"].font.size = Pt(12)
    styles["Title"].font.name = "Times New Roman"
    styles["Title"].font.size = Pt(22)
    for style_name in ["Heading 1", "Heading 2", "Heading 3"]:
        styles[style_name].font.name = "Times New Roman"
        styles[style_name].font.bold = True

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer_run = footer.add_run("TrafficVision AI Final Report - Salam Aladas - 210404070")
    footer_run.font.size = Pt(9)


def add_cover(doc: Document) -> None:
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("TrafficVision AI\nBitirme Projesi Final Raporu")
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
    info.add_run("Bölüm: Bilgisayar Mühendisliği / Yazılım Geliştirme Odaklı Bitirme Projesi\n")
    info.add_run("Tarih: 2026")

    doc.add_paragraph()
    note = doc.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    note.add_run(
        "Bu rapor; proje kaynak kodu, veri seti çıktıları, analiz raporları, dashboard dosyaları "
        "ve literatür notları temel alınarak hazırlanmıştır."
    )
    doc.add_page_break()


def add_toc(doc: Document) -> None:
    doc.add_heading("İçindekiler", level=1)
    sections = [
        "Özet",
        "Abstract",
        "Giriş ve Amaç",
        "Genel Bilgiler ve Literatür Taraması",
        "Yöntem ve Sistem Mimarisi",
        "Veri Setleri (CADP / Kaggle / DoTA Konumlandırması)",
        "YOLOv8 Araç Tespiti",
        "Araç Takibi ve Davranış Analizi",
        "Risk Tespiti ve Evidence Üretimi",
        "Web Dashboard",
        "Bulgular ve Sonuçlar",
        "Tartışma ve Değerlendirme",
        "Sonuç ve Öneriler",
        "Kaynakça",
        "Ekler",
        "Özgeçmiş",
    ]
    for index, section in enumerate(sections, start=1):
        doc.add_paragraph(f"{index}. {section}")
    doc.add_page_break()


def add_sections(doc: Document, rows: list[dict[str, str]], stats: dict[str, object]) -> None:
    final_metadata_rows = read_csv_file(FINAL_METADATA_PATH)
    working_metadata_rows = read_csv_file(WORKING_METADATA_PATH)
    ready_manifest = read_manifest(READY_MANIFEST_PATH)

    doc.add_heading("Özet", level=1)
    add_paragraph(
        doc,
        "TrafficVision AI, kayıtlı trafik videolarını analiz ederek araç hareketlerini zaman boyunca "
        "takip eden ve trafik davranışını Normal veya Anormal olarak sınıflandıran web tabanlı bir "
        "yapay zeka prototipidir. Projede YOLOv8, yalnızca ilk nesne tespiti katmanı olarak kullanılmıştır. "
        "Asıl karar; takip edilen nesnelerin hareket geçmişi, hız değişimi, durma süresi, yön bilgisi, "
        "birbirine yaklaşma davranışı ve yoğunluk göstergeleri üzerinden verilmiştir.",
    )
    add_paragraph(
        doc,
        f"Deneysel çalışmada {stats['total_videos']} video işlenmiş, {stats['total_objects']} araç/nesne "
        f"sayımı yapılmış ve {stats['total_events']} potansiyel davranış olayı üretilmiştir. Sistem, "
        f"{stats['normal_count']} videoyu Normal ve {stats['anormal_count']} videoyu Anormal olarak "
        "raporlamıştır. Her analiz için işaretlenmiş video, kanıt görseli, JSON, CSV, PDF ve HTML "
        "dashboard çıktıları oluşturulmuştur.",
    )
    add_paragraph(
        doc,
        "Bu çalışmanın temel katkısı, trafik videosunu tek karelik bir nesne tespit problemi olarak değil, "
        "zaman içinde değişen bir hareket dizisi olarak ele almasıdır. Bu nedenle sistem yalnızca araç "
        "varlığını göstermemekte; potansiyel ani duruş, riskli yaklaşma, göreli yüksek hız, ters yön ve "
        "yoğunluk gibi insan incelemesi gerektirebilecek olayları açıklanabilir biçimde raporlamaktadır.",
    )

    doc.add_heading("Abstract", level=1)
    add_paragraph(
        doc,
        "TrafficVision AI is a web-based artificial intelligence prototype that analyzes recorded traffic "
        "videos, tracks vehicle movements over time, and classifies traffic behavior as Normal or Abnormal. "
        "YOLOv8 is used as the initial object detection layer, while the final behavior decision is based on "
        "tracking, temporal feature extraction, event rules, evidence generation, and dashboard reporting.",
    )
    add_paragraph(
        doc,
        f"In the experimental subset, {stats['total_videos']} videos were processed. The system counted "
        f"{stats['total_objects']} traffic objects and generated {stats['total_events']} potential behavior "
        "events. The generated outputs include annotated videos, evidence images, HTML dashboards, PDF "
        "reports, JSON files, and CSV summaries. The prototype demonstrates that traffic behavior analysis "
        "requires temporal reasoning beyond single-frame object detection.",
    )

    doc.add_heading("Kısaltmalar ve Kullanılan Teknolojiler", level=1)
    add_table(
        doc,
        ["Kısaltma / Teknoloji", "Açıklama", "Projede Kullanımı"],
        [
            ["YOLOv8", "You Only Look Once tabanlı nesne tespiti", "Araç, otobüs, kamyon, motosiklet, bisiklet ve yaya tespiti"],
            ["OpenCV", "Görüntü/video işleme kütüphanesi", "Video okuma, kare işleme, çıktı videosu ve kanıt görseli üretimi"],
            ["SQLite", "Dosya tabanlı ilişkisel veritabanı", "Kullanıcılar, analizler, olaylar, raporlar ve kanıt kayıtları"],
            ["Flask", "Python web framework", "Login, dashboard, dataset, events, reports ve analysis detail sayfaları"],
            ["CADP", "CCTV Traffic Camera Accident Dataset", "Kaza, riskli yaklaşma ve ani duruş örnekleri için destek veri seti"],
            ["Kaggle CCTV", "Highway traffic videos dataset", "Normal trafik akışı ve baseline örnekleri"],
            ["DoTA", "Detection of Traffic Anomaly", "Projenin ana akademik trafik anomali veri seti konumlandırması"],
        ],
    )

    doc.add_heading("Giriş ve Amaç", level=1)
    add_paragraph(
        doc,
        "Akıllı şehir ve ulaşım sistemlerinde trafik kameraları, yol güvenliği ve trafik planlama için "
        "önemli bir veri kaynağıdır. Ancak bir videodaki her kareyi bağımsız görüntü olarak ele almak, "
        "trafik davranışını anlamak için yeterli değildir. Bir aracın ani durması, iki aracın giderek "
        "birbirine yaklaşması veya sahnedeki araç yoğunluğunun artması, ancak ardışık karelerin birlikte "
        "incelenmesiyle anlaşılabilir.",
    )
    add_paragraph(
        doc,
        "Bu projenin amacı, kayıtlı trafik videoları üzerinde çalışan, araçları tespit eden, takip eden, "
        "hareket geçmişinden zamansal özellik çıkaran ve normal/anormal trafik davranışını raporlayan "
        "bütünleşik bir yazılım prototipi geliştirmektir. Sistem hukuki ceza veya resmi ihlal kararı "
        "vermez; yalnızca insan incelemesi için potansiyel riskli davranış olaylarını işaretler.",
    )
    add_paragraph(
        doc,
        "Proje kapsamı; Python, OpenCV, Ultralytics YOLOv8, hafif takip algoritması, kural tabanlı "
        "zamansal davranış analizi, SQLite veritabanı, Flask tabanlı web dashboard ve rapor üretim "
        "modüllerini içerir. Bu yapı, bitirme projesini yalnızca model çalıştıran bir demo olmaktan "
        "çıkarıp uçtan uca izlenebilir bir video analitik sistemine dönüştürür.",
    )

    doc.add_heading("Genel Bilgiler ve Literatür Taraması", level=1)
    add_paragraph(
        doc,
        "Literatürde trafik video analizi çalışmaları genel olarak üç ana bileşene ayrılır: nesne tespiti, "
        "çoklu nesne takibi ve zamansal davranış/anomali analizi. YOLO ailesi, tek kare üzerinde hızlı "
        "nesne tespiti için yaygın şekilde kullanılır. Buna karşılık trafik davranışı, nesnenin yalnızca "
        "hangi karede bulunduğunu değil, zaman içinde nasıl hareket ettiğini de gerektirir.",
    )
    add_paragraph(
        doc,
        "SORT, DeepSORT ve ByteTrack gibi takip yaklaşımları, tespit edilen nesnelere kareler boyunca "
        "kimlik atayarak hareket geçmişi oluşturur. Video anomali tespiti literatürü ise ani duruş, "
        "yakın çarpışma, ters yön hareketi ve sıra dışı hız değişimi gibi olayların zamansal desenlerle "
        "ilişkili olduğunu göstermektedir. TrafficVision AI bu çizgiyi izleyerek tespiti, takip ve "
        "zamansal davranış analiziyle birleştirir.",
    )
    add_paragraph(
        doc,
        "Endüstriyel video analitik platformları da benzer biçimde yalnızca model çıktısı üretmez; veri "
        "kaynağı yönetimi, olay geçmişi, dashboard, rapor ve kanıt görseli gibi katmanlar sunar. Bu nedenle "
        "projede kullanıcı girişi, Admin/Viewer rolleri, analiz geçmişi, olay sayfası, rapor sayfası, "
        "veri seti doğrulama ekranı ve kanıt galerisi eklenmiştir.",
    )
    add_table(
        doc,
        ["Alan", "Literatürdeki Yaklaşım", "TrafficVision AI Karşılığı"],
        [
            ["Nesne tespiti", "YOLO, Faster R-CNN, SSD", "YOLOv8n ile araç/yaya tespiti"],
            ["Takip", "SORT, DeepSORT, ByteTrack", "IoU + merkez mesafesi tabanlı hafif takip"],
            ["Anomali", "Trajectory ve temporal feature analizi", "Ani duruş, riskli yaklaşma, göreli hız"],
            ["Raporlama", "Dashboard ve olay geçmişi", "HTML/PDF/CSV/JSON, SQLite, evidence gallery"],
        ],
    )

    doc.add_heading("Yöntem ve Sistem Mimarisi", level=1)
    add_paragraph(
        doc,
        "Sistem mimarisi katmanlı olarak tasarlanmıştır. Veri seti katmanı video ve metadata dosyalarını "
        "sağlar. Tespit katmanı YOLOv8 ile trafik nesnelerini bulur. Takip katmanı her nesneye track ID "
        "atar. Zamansal özellik çıkarımı katmanı hız, durma süresi, yön değişimi, aktif takip sayısı ve "
        "nesneler arası mesafe gibi değerleri üretir. Davranış analizi katmanı bu özelliklerden olay "
        "çıkarır. Son katmanlar ise sınıflandırma, kanıt üretimi, raporlama, veritabanı ve web arayüzüdür.",
    )
    add_bullets(
        doc,
        [
            "Dataset -> Video Analysis -> YOLOv8 Detection -> Tracking -> Temporal Feature Extraction",
            "Behavior Analysis -> Normal / Anormal Classification -> Evidence Generation",
            "SQLite Database -> Web Dashboard -> HTML/PDF/CSV/JSON Reports",
        ],
    )
    add_paragraph(
        doc,
        "Ana analiz sınıfı `TrafficVideoAnalyzer` olarak konumlandırılmıştır. Bu sınıf videoyu OpenCV ile "
        "okur, her karede tespit ve takip işlemini çalıştırır, olay oluştuğunda kanıt görseli üretir, "
        "işaretlenmiş videoyu yazar ve analiz sonunda rapor dosyalarını oluşturur. Böylece modüller arası "
        "sorumluluk ayrımı korunmuştur.",
    )
    add_table(
        doc,
        ["Modül", "Görev"],
        [
            ["detector.py", "YOLOv8 modelini yükler ve izin verilen trafik sınıflarını tespit eder."],
            ["tracker.py", "IoU ve merkez mesafesi ile nesneleri kareler boyunca takip eder."],
            ["anomaly.py", "Ani duruş, riskli yaklaşma, ters yön ve göreli hız olaylarını üretir."],
            ["congestion.py", "Aktif track sayısı ve ortalama hızdan trafik yoğunluğunu tahmin eder."],
            ["reports.py", "HTML, PDF, CSV ve JSON raporlarını oluşturur."],
            ["database.py", "Kullanıcı, video, analiz, olay, kanıt ve rapor kayıtlarını SQLite'a yazar."],
            ["web_app.py", "Flask tabanlı dashboard, analiz, olay, rapor ve dataset ekranlarını sunar."],
        ],
    )

    doc.add_heading("Veri Setleri (CADP / Kaggle / DoTA Konumlandırması)", level=1)
    add_paragraph(
        doc,
        "Projede kullanılan veri seti yaklaşımı iki katmanlıdır. Kaggle highway traffic videos dataset, "
        "temiz ve normal trafik örnekleri için çalışma/prototip veri kaynağı olarak kullanılmıştır. CADP "
        "kaynaklı kaza veya riskli yaklaşma sahneleri ise görsel olarak daha açıklanabilir anormal olay "
        "örnekleri sağlamak için seçilmiştir. DoTA ise projenin akademik yönelimi açısından ana trafik "
        "anomali veri seti adayı olarak konumlandırılmıştır.",
    )
    add_paragraph(
        doc,
        "Final deney klasöründe normal trafik, near-collision/risky approach, accident, sudden stop ve "
        "high relative speed senaryoları temsil edilmiştir. Sistem veri setini model eğitmek için değil, "
        "çalışan prototipi test etmek, senaryoları karşılaştırmak ve rapor çıktısı üretmek için kullanır.",
    )
    if ready_manifest:
        add_table(
            doc,
            ["Ready Dataset Alanı", "Değer"],
            [
                ["Dataset adı", ready_manifest.get("dataset_name", "")],
                ["Toplam video", ready_manifest.get("total_videos", "")],
                ["Normal video", ready_manifest.get("normal_videos", "")],
                ["Anormal video", ready_manifest.get("anormal_videos", "")],
                ["Metadata", ready_manifest.get("metadata", "")],
                ["Video kökü", ready_manifest.get("videos_root", "")],
            ],
        )
    add_paragraph(
        doc,
        "Kullanılan final savunma alt kümesi, `dataset/annotations/final_defense_dota_cadp_14_metadata.csv` "
        "dosyasıyla tanımlanmıştır. Bu dosya her video için etiket, senaryo, beklenen olay tipi, veri kaynağı, "
        "savunmadaki rol ve beklenen görsel kanıt bilgisini içerir. Böylece deney tasarımı yalnızca dosya "
        "adlarından oluşmaz; her videonun rapordaki amacı da açıkça belirtilir.",
    )
    add_table(
        doc,
        ["Alan", "Değer"],
        [
            ["Final metadata dosyası", FINAL_METADATA_PATH.relative_to(ROOT)],
            ["Final deney video sayısı", len(final_metadata_rows)],
            ["İşlenen sonuç satırı", len(rows)],
            ["Working metadata dosyası", WORKING_METADATA_PATH.relative_to(ROOT)],
            ["Working metadata video sayısı", len(working_metadata_rows)],
        ],
    )
    add_table(
        doc,
        ["Senaryo", "Video Sayısı"],
        [[scenario or "Belirtilmemiş", count] for scenario, count in stats["scenario_counts"].items()],
    )
    add_table(
        doc,
        ["Etiket", "Video Sayısı"],
        [[label or "Belirtilmemiş", count] for label, count in stats["label_counts"].items()],
    )
    add_table(
        doc,
        ["Video", "Etiket", "Senaryo", "Kaynak", "Savunmadaki Rol", "Beklenen Görsel Kanıt"],
        [
            [
                row.get("video_name", ""),
                row.get("label", ""),
                row.get("scenario", ""),
                row.get("source_dataset", ""),
                row.get("defense_role", ""),
                row.get("expected_visual_evidence", "")[:95],
            ]
            for row in final_metadata_rows
        ],
    )
    add_paragraph(
        doc,
        "Normal sınıftaki videolar, sistemin hatalı biçimde risk üretmemesini göstermek için kullanılmıştır. "
        "Anormal sınıftaki CADP tabanlı videolar ise riskli yaklaşma, ani duruş, kaza/çarpışma ve göreli yüksek "
        "hız gibi zamansal olayları kanıt görselleriyle göstermek amacıyla seçilmiştir. DoTA, rapor ve savunmada "
        "ana trafik anomali veri seti yönelimi olarak açıklanmış; yerel çalışma ortamında erişilebilir video "
        "dosyaları CADP ve Kaggle kaynaklarından oluşturulan final alt kümesiyle yürütülmüştür.",
    )
    doc.add_heading("Veri Seti Görsel Örnekleri", level=2)
    add_image_grid(
        doc,
        [
            ("outputs/normal_highway_01_preview.jpg", "Normal baseline: normal_highway_01"),
            ("outputs/normal_highway_02_preview.jpg", "Normal baseline: normal_highway_02"),
            ("outputs/normal_highway_03_preview.jpg", "Normal baseline: normal_highway_03"),
            ("outputs/cadp_accident_01_preview.jpg", "CADP accident: cadp_accident_01"),
            ("outputs/dota_near_collision_02_preview.jpg", "Near collision: dota_near_collision_02"),
            ("outputs/dota_risky_approach_01_preview.jpg", "Risky approach: dota_risky_approach_01"),
            ("outputs/dota_sudden_stop_01_preview.jpg", "Sudden stop: dota_sudden_stop_01"),
            ("outputs/dota_high_relative_speed_01_preview.jpg", "Relative speed: dota_high_relative_speed_01"),
        ],
    )

    doc.add_heading("YOLOv8 Araç Tespiti", level=1)
    add_paragraph(
        doc,
        "Tespit katmanında `yolov8n.pt` modeli kullanılmıştır. YOLOv8n seçimi, bitirme projesi "
        "prototipinde hız ve kaynak kullanımı açısından dengeli olduğu için tercih edilmiştir. Model, "
        "her karede yalnızca trafik açısından anlamlı sınıfları üretir: car, bus, truck, motorcycle, "
        "bicycle ve person. Güven eşiği varsayılan olarak 0.35'tir.",
    )
    add_paragraph(
        doc,
        "Tespitler, bounding box koordinatı, sınıf adı ve güven değeriyle temsil edilir. Ayrıca çok küçük "
        "veya sahnenin çok büyük bölümünü kaplayan hatalı kutuların etkisini azaltmak için alan oranı "
        "kontrolü uygulanır. Bu aşama tek başına nihai karar vermez; yalnızca sonraki takip ve davranış "
        "analizi için ham gözlemleri sağlar.",
    )
    add_table(
        doc,
        ["Parametre", "Değer", "Açıklama"],
        [
            ["Model", "yolov8n.pt", "Önceden eğitilmiş hafif YOLOv8 modeli"],
            ["Güven eşiği", "0.35", "Düşük güvenli tespitleri azaltır"],
            ["İzin verilen sınıflar", "car, bus, truck, motorcycle, bicycle, person", "Trafik bağlamına uygun sınıflar"],
            ["Min alan oranı", "0.0002", "Çok küçük kutuları filtreler"],
            ["Max alan oranı", "0.70", "Aşırı büyük kutuları filtreler"],
        ],
    )

    doc.add_heading("Araç Takibi ve Davranış Analizi", level=1)
    add_paragraph(
        doc,
        "Takip katmanı, tespitleri kareler boyunca ilişkilendirerek her nesneye sabit bir track ID verir. "
        "Bu işlem için IoU benzerliği ve merkez noktası mesafesi birlikte kullanılmıştır. Takipte IoU "
        "eşiği 0.30, merkez mesafesi eşiği 85 piksel, minimum doğrulanmış track sayısı 3 ve maksimum "
        "kayıp kare sayısı 25 olarak yapılandırılmıştır.",
    )
    add_paragraph(
        doc,
        "Her track için merkez noktası geçmişi tutulur. Bu geçmiş; piksel/kare hız, pencere içindeki yer "
        "değiştirme, durma süresi, yön değişimi ve diğer track'lere mesafe gibi zamansal özelliklerin "
        "hesaplanmasını sağlar. Böylece sistem, tek bir karedeki nesne varlığından ziyade hareketin "
        "zaman içindeki değişimini analiz eder.",
    )
    add_numbered(
        doc,
        [
            "Kare OpenCV ile okunur.",
            "YOLOv8 ilgili trafik nesnelerini tespit eder.",
            "Tracker, tespitleri önceki track'lerle eşleştirir.",
            "Sayaç ve yoğunluk modülü aktif track bilgilerini günceller.",
            "AnomalyDetector, zamansal olay kurallarını değerlendirir.",
            "Olay varsa kanıt görseli kaydedilir ve rapor verisine eklenir.",
        ],
    )

    doc.add_heading("Risk Tespiti ve Evidence Üretimi", level=1)
    add_paragraph(
        doc,
        "Risk tespit katmanı kural tabanlıdır ve bu nedenle açıklanabilir sonuç üretir. Ani duruş için "
        "düşük hızın belirli süre devam etmesi ve öncesinde anlamlı hareket bulunması gerekir. Göreli "
        "yüksek hız için aracın sahnedeki referans hıza göre belirgin daha hızlı hareket etmesi aranır. "
        "Riskli yaklaşma için iki track arasındaki mesafenin belirli bir pencere içinde hızla kapanması "
        "ve güncel mesafenin eşik altına düşmesi gerekir.",
    )
    add_paragraph(
        doc,
        "Olay oluştuğunda sistem yalnızca metin kaydı üretmez; ilgili kareyi bounding box, track ID, olay "
        "adı ve risk bilgisiyle işaretleyerek `outputs/<video>_events/` klasörüne kanıt görseli olarak "
        "kaydeder. Bu yaklaşım, dashboard ve PDF raporunda kararın görsel olarak doğrulanabilmesini sağlar.",
    )
    add_table(
        doc,
        ["Olay Tipi", "Temel Mantık", "Çıktı"],
        [
            ["Ani duruş", "Hızın 1.5 px/kare altına düşmesi ve en az 30 kare sürmesi", "Risk seviyesi, süre, önceki hız"],
            ["Göreli yüksek hız", "Sahne referans hızının 2.4 katı veya 10 px/kare üstü hareket", "Risk skoru, güven skoru"],
            ["Riskli yaklaşma", "İki track arasındaki mesafenin 12 karelik pencerede hızlı kapanması", "Track çifti ve kanıt karesi"],
            ["Ters yön", "Kalibre edilmiş beklenen yöne aykırı yer değiştirme", "Yön açıklaması ve displacement"],
            ["Yoğunluk", "Aktif track sayısı ve ortalama hıza göre sınıflandırma", "Hafif/Orta/Yoğun trafik"],
        ],
    )
    add_image(doc, "outputs/cadp_accident_01_preview.jpg", "Şekil 1. Analiz videosundan işaretlenmiş önizleme karesi.")
    add_image(
        doc,
        "outputs/cadp_accident_01_events/cadp_accident_01_near_collision___risky_approach_id2_frame47.jpg",
        "Şekil 2. Riskli yaklaşma olayı için üretilmiş kanıt görseli.",
    )
    add_image(
        doc,
        "outputs/dota_sudden_stop_01_events/dota_sudden_stop_01_sudden_stop_id7_frame175.jpg",
        "Şekil 3. Ani duruş olayı için üretilmiş kanıt görseli.",
    )
    doc.add_heading("Genişletilmiş Kanıt Galerisi", level=2)
    add_paragraph(
        doc,
        "Aşağıdaki görseller, raporda açıklanan davranış kurallarının gerçek çıktı karşılıklarını gösterir. "
        "Her görsel analiz sırasında otomatik üretilmiş olup ilgili video adı, olay tipi, track ID ve frame "
        "numarasıyla dosyalanmıştır.",
    )
    add_image_grid(
        doc,
        [
            (
                "outputs/cadp_accident_01_events/cadp_accident_01_near_collision___risky_approach_id2_frame49.jpg",
                "CADP accident 01: riskli yaklaşma kanıtı",
            ),
            (
                "outputs/cadp_accident_02_events/cadp_accident_02_near_collision___risky_approach_id8_frame237.jpg",
                "CADP accident 02: riskli yaklaşma kanıtı",
            ),
            (
                "outputs/cadp_accident_03_events/cadp_accident_03_relative_high_speed_movement_id15_frame237.jpg",
                "CADP accident 03: göreli yüksek hız kanıtı",
            ),
            (
                "outputs/dota_near_collision_02_events/dota_near_collision_02_near_collision___risky_approach_id6_frame112.jpg",
                "Near collision 02: araçlar arası mesafe kapanması",
            ),
            (
                "outputs/dota_risky_approach_01_events/dota_risky_approach_01_near_collision___risky_approach_id17_frame175.jpg",
                "Risky approach 01: yaklaşma olayı",
            ),
            (
                "outputs/dota_risky_approach_02_events/dota_risky_approach_02_near_collision___risky_approach_id5_frame82.jpg",
                "Risky approach 02: zaman çizelgesi kanıtı",
            ),
            (
                "outputs/dota_sudden_stop_02_events/dota_sudden_stop_02_sudden_stop_id33_frame292.jpg",
                "Sudden stop 02: ani duruş kanıtı",
            ),
            (
                "outputs/dota_high_relative_speed_01_events/dota_high_relative_speed_01_relative_high_speed_movement_id32_frame202.jpg",
                "High relative speed 01: göreli hız kanıtı",
            ),
            (
                "outputs/traffic_sample_events/traffic_sample_near_collision___risky_approach_id26_frame183.jpg",
                "Demo video: riskli yaklaşma kanıtı",
            ),
            (
                "outputs/wrong_way_demo_events/wrong_way_demo_near_collision___risky_approach_id1_frame11.jpg",
                "Wrong-way demo: riskli olay kanıtı",
            ),
        ],
    )

    doc.add_heading("Web Dashboard", level=1)
    add_paragraph(
        doc,
        "Web arayüzü Flask ile geliştirilmiştir ve sistemin sonuçlarını terminal çıktısına bağımlı kalmadan "
        "incelemeyi sağlar. Arayüzde login ekranı, izleme paneli, yeni analiz ekranı, analiz geçmişi, olaylar, "
        "raporlar, veri seti, veri seti doğrulama, olay zaman çizelgesi, risk zeka haritası ve sistem mimarisi "
        "sayfaları bulunmaktadır.",
    )
    add_paragraph(
        doc,
        "Kullanıcı rolleri Admin ve Viewer olarak ayrılmıştır. Admin kullanıcı yeni analiz çalıştırabilir, "
        "video seçebilir veya yükleyebilir. Viewer kullanıcı ise sonuçları, olayları, kanıt görsellerini ve "
        "raporları salt-okunur biçimde inceleyebilir. Parolalar SQLite veritabanında PBKDF2 tabanlı hash "
        "olarak saklanır.",
    )
    add_table(
        doc,
        ["Sayfa", "İçerik"],
        [
            ["Dashboard", "Toplam analiz, nesne sayısı, olay sayısı, normal/anormal dağılımı"],
            ["New Analysis", "Video seçimi/yükleme, line-y, max-frames, confidence, wrong-way direction"],
            ["Analysis Detail", "Karar, gerekçe, video, kanıt galerisi, olay açıklamaları"],
            ["Events", "Olay tipi, zaman, track ID, risk seviyesi, kanıt bağlantısı"],
            ["Reports", "HTML, PDF, CSV, JSON, video ve preview rapor bağlantıları"],
            ["Dataset", "Video adı, senaryo, etiket, kaynak ve deney metadata bilgisi"],
        ],
    )
    add_paragraph(
        doc,
        "Dashboard katmanı, üretilen dosyaları kullanıcıya tek ekrandan erişilebilir hale getirir. Her analiz "
        "çalışması için aynı kök ada sahip video, preview image, event evidence, HTML dashboard, PDF raporu, "
        "JSON raporu ve CSV raporu oluşturulur. Bu yapı savunma sırasında sonuçların tekrar incelenmesini ve "
        "dosya bazlı teslimin düzenli kalmasını sağlar.",
    )
    add_table(
        doc,
        ["Çıktı Türü", "Konum", "Amaç"],
        [
            ["Annotated video", "outputs/*_analyzed.mp4", "Bounding box, track ID, sayaç çizgisi ve olay etiketleriyle işlenmiş video"],
            ["Preview image", "outputs/*_preview.jpg", "Analiz kartları ve rapor içinde hızlı görsel özet"],
            ["Evidence image", "outputs/*_events/*.jpg", "Olay anındaki kanıt karesi"],
            ["HTML dashboard", "reports/*_dashboard.html", "Tarayıcıda açılabilir etkileşimsiz analiz paneli"],
            ["PDF report", "reports/*_report.pdf", "Teslim ve arşiv için taşınabilir rapor"],
            ["JSON report", "reports/*_report.json", "Makine tarafından okunabilir detaylı çıktı"],
            ["CSV report", "reports/*_report.csv", "Tablo/Excel uyumlu özet çıktı"],
            ["SQLite DB", "database/trafficvision.db", "Kullanıcı, analiz, olay, kanıt ve rapor kayıtları"],
        ],
    )

    doc.add_heading("Bulgular ve Sonuçlar", level=1)
    add_paragraph(
        doc,
        f"Deneysel çalışmada toplam {stats['total_videos']} video analiz edilmiştir. Bu videolarda sistem "
        f"{stats['total_objects']} nesne sayımı yapmış ve {stats['total_events']} potansiyel davranış olayı "
        "tespit etmiştir. Normal trafik örneklerinde riskli davranış olayı üretilmemiş, anormal etiketli "
        "örneklerin büyük bölümünde riskli yaklaşma, ani duruş veya göreli yüksek hız olayları raporlanmıştır.",
    )
    add_table(
        doc,
        ["Metrik", "Değer"],
        [
            ["Toplam video", stats["total_videos"]],
            ["Normal karar", stats["normal_count"]],
            ["Anormal karar", stats["anormal_count"]],
            ["Toplam sayılan nesne", stats["total_objects"]],
            ["Toplam davranış olayı", stats["total_events"]],
        ],
    )
    add_table(
        doc,
        ["Yoğunluk Seviyesi", "Video Sayısı"],
        [[level or "Belirtilmemiş", count] for level, count in stats["congestion_counts"].items()],
    )
    selected_rows = rows[:14]
    add_table(
        doc,
        ["Video", "Etiket", "Karar", "Olay", "Yoğunluk", "Özet"],
        [
            [
                row.get("video_name", ""),
                row.get("label", ""),
                row.get("behavior_classification", ""),
                row.get("behavior_events", ""),
                row.get("congestion_level", ""),
                row.get("event_summary", "")[:90],
            ]
            for row in selected_rows
        ],
    )
    add_paragraph(
        doc,
        "Bulgular, sistemin normal örneklerde olay üretmeme eğilimini ve anormal örneklerde kanıtlı olay "
        "üretebilme kapasitesini göstermektedir. Ancak sonuçlar mutlak trafik ihlali veya gerçek dünya hız "
        "ölçümü olarak yorumlanmamalıdır. Sistem piksel/kare tabanlı ve kamera açısına bağlı analiz yapar.",
    )

    doc.add_heading("Tartışma ve Değerlendirme", level=1)
    add_paragraph(
        doc,
        "TrafficVision AI, açıklanabilir bir prototip olarak güçlüdür çünkü her anormal kararı olay tipi, "
        "zaman, track ID, risk seviyesi, açıklama ve kanıt görseliyle ilişkilendirir. Bu özellik, bitirme "
        "projesi savunmasında sistemin kara kutu gibi görünmesini engeller ve kararın nasıl oluştuğunu "
        "göstermeye yardımcı olur.",
    )
    add_paragraph(
        doc,
        "Bununla birlikte sistemin sınırlılıkları vardır. Hız değeri gerçek dünya km/h ölçümü değil, piksel/kare "
        "ölçümüdür. Ters yön tespiti güvenilir çalışmak için sahne yön kalibrasyonu gerektirir. Basit takip "
        "yaklaşımı yoğun trafikte veya örtüşme durumlarında kimlik kaybı yaşayabilir. Ayrıca kullanılan veri "
        "seti küçük bir alt kümedir; daha büyük DoTA/CADP değerlendirmesi gelecek çalışma olarak gereklidir.",
    )
    add_paragraph(
        doc,
        "Kural tabanlı yaklaşımın avantajı açıklanabilirliktir; dezavantajı ise eşiklerin kamera açısı ve "
        "sahne koşullarına duyarlı olmasıdır. Gelecekte bu kurallar, CNN-LSTM veya Transformer tabanlı "
        "zamansal modellerle desteklenebilir. DeepSORT veya ByteTrack entegrasyonu da takip kararlılığını "
        "artıracaktır.",
    )

    doc.add_heading("Sonuç ve Öneriler", level=1)
    add_paragraph(
        doc,
        "Bu bitirme projesinde TrafficVision AI adlı video tabanlı trafik davranışı analiz sistemi geliştirilmiştir. "
        "Sistem, kayıtlı trafik videolarını analiz ederek YOLOv8 ile nesne tespiti yapmakta, nesneleri zaman boyunca "
        "takip etmekte, zamansal özelliklerden davranış olayları çıkarmakta ve sonucu Normal/Anormal olarak "
        "raporlamaktadır.",
    )
    add_paragraph(
        doc,
        "Proje; tespit, takip, davranış analizi, kanıt üretimi, raporlama, veritabanı ve web dashboard katmanlarını "
        "birleştirdiği için yalnızca nesne tespiti demosu değildir. Üretilen analiz videoları, kanıt görselleri, "
        "PDF/HTML/CSV/JSON raporları ve SQLite kayıtları sistemi teslim edilebilir ve incelenebilir hale getirir.",
    )
    add_bullets(
        doc,
        [
            "Daha büyük ve dengeli DoTA/CADP veri seti ile nicel değerlendirme yapılmalıdır.",
            "DeepSORT veya ByteTrack ile takip kimliği kararlılığı artırılmalıdır.",
            "Kamera kalibrasyonu eklenerek piksel/kare hız yerine yaklaşık gerçek dünya hız ölçümü hedeflenmelidir.",
            "Şerit tabanlı analiz ve yön kalibrasyonu daha kullanıcı dostu hale getirilmelidir.",
            "LSTM veya Transformer tabanlı öğrenen zamansal modeller gelecek sürümde denenmelidir.",
        ],
    )

    doc.add_heading("Kaynakça", level=1)
    references = [
        "Bewley, A., Ge, Z., Ott, L., Ramos, F., & Upcroft, B. (2016). Simple online and realtime tracking. IEEE ICIP.",
        "Bochkovskiy, A., Wang, C.-Y., & Liao, H.-Y. M. (2020). YOLOv4: Optimal speed and accuracy of object detection. arXiv.",
        "Kaggle. (2021). Highway traffic videos dataset. https://www.kaggle.com/datasets/aryashah2k/highway-traffic-videos-dataset",
        "Ramachandra, B., & Jones, M. J. (2020). Street Scene: A new dataset and evaluation protocol for video anomaly detection. WACV.",
        "Redmon, J., Divvala, S., Girshick, R., & Farhadi, A. (2016). You only look once: Unified, real-time object detection. CVPR.",
        "Redmon, J., & Farhadi, A. (2018). YOLOv3: An incremental improvement. arXiv.",
        "Sultani, W., Chen, C., & Shah, M. (2018). Real-world anomaly detection in surveillance videos. CVPR.",
        "Ultralytics. (2026). Ultralytics YOLOv8 documentation. https://docs.ultralytics.com/models/yolov8/",
        "Wojke, N., Bewley, A., & Paulus, D. (2017). Simple online and realtime tracking with a deep association metric. IEEE ICIP.",
        "Yao, Y., Wang, X., Xu, M., Pu, Z., Wang, E., Atkins, E., & Crandall, D. (2020). When, where, and what? A new dataset for anomaly detection in driving videos. arXiv.",
        "Zhang, Y., Sun, P., Jiang, Y., Yu, D., Weng, F., Yuan, Z., Luo, P., Liu, W., & Wang, X. (2022). ByteTrack: Multi-object tracking by associating every detection box. ECCV.",
        "OpenCV. (2026). OpenCV documentation. https://docs.opencv.org/",
        "Pallets. (2026). Flask documentation. https://flask.palletsprojects.com/",
        "SQLite Consortium. (2026). SQLite documentation. https://www.sqlite.org/docs.html",
        "NVIDIA. (2026). NVIDIA Metropolis intelligent video analytics platform. https://www.nvidia.com/",
        "Google Cloud. (2026). Video Intelligence API documentation. https://cloud.google.com/video-intelligence/docs",
    ]
    for reference in references:
        paragraph = doc.add_paragraph(reference)
        paragraph.paragraph_format.first_line_indent = Inches(-0.25)
        paragraph.paragraph_format.left_indent = Inches(0.25)

    doc.add_heading("Ekler", level=1)
    add_paragraph(doc, "Ek-1: Proje klasöründe üretilen ana çıktılar aşağıdaki konumlarda saklanmaktadır.")
    add_bullets(
        doc,
        [
            "İşaretlenmiş analiz videoları: outputs/*_analyzed.mp4",
            "Kanıt görselleri: outputs/*_events/*.jpg",
            "HTML dashboard raporları: reports/*_dashboard.html",
            "PDF raporları: reports/*_report.pdf",
            "JSON raporları: reports/*_report.json",
            "CSV raporları: reports/*_report.csv",
            "Veri seti özeti: reports/dataset_summary.csv",
            "SQLite veritabanı: database/trafficvision.db",
        ],
    )
    add_paragraph(doc, "Ek-2: Komut satırı örnekleri.")
    add_bullets(
        doc,
        [
            "python main.py --video videos\\traffic_sample.mp4 --line-y 420 --max-frames 300",
            "python main.py --dataset dataset\\annotations\\dataset_metadata.csv",
            "python -m traffic_ai.web_app",
        ],
    )

    doc.add_heading("Özgeçmiş", level=1)
    add_paragraph(
        doc,
        "Salam Aladas, 210404070 öğrenci numarasıyla yazılım geliştirme, bilgisayarlı görü ve web tabanlı "
        "uygulama geliştirme alanlarında çalışmalar yürütmektedir. TrafficVision AI bitirme projesi kapsamında "
        "Python, OpenCV, YOLOv8, Flask, SQLite, raporlama ve video tabanlı davranış analizi konularını birlikte "
        "kullanarak uçtan uca çalışan bir yapay zeka prototipi geliştirmiştir.",
    )


def main() -> None:
    rows = read_summary()
    stats = summary_stats(rows)
    doc = Document()
    configure_document(doc)
    add_cover(doc)
    add_toc(doc)
    add_sections(doc, rows, stats)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT_PATH)
    print(OUTPUT_PATH)


if __name__ == "__main__":
    main()
