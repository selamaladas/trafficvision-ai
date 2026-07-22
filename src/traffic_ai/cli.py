import argparse
import csv
from html import escape
import os
from pathlib import Path
import sys

from traffic_ai.config import AnalyzerConfig
from traffic_ai.reports import classify_traffic_behavior
from traffic_ai.video_processor import TrafficVideoAnalyzer


CONGESTION_LABELS = {
    "Unknown": "Bilinmiyor",
    "Light traffic": "Hafif trafik",
    "Moderate congestion": "Orta yoğunluk",
    "Heavy congestion": "Yoğun trafik",
}


def display_congestion(level: str) -> str:
    return CONGESTION_LABELS.get(level, level)


def build_parser() -> argparse.ArgumentParser:
    # Komut satırı iki modda çalışır:
    # --video tek video analizi, --dataset ise CSV metadata dosyasındaki tüm videoları toplu analiz eder.
    parser = argparse.ArgumentParser(
        description="YOLO, takip ve davranış kuralları ile kayıtlı trafik videolarını analiz eder."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--video", help="Kayıtlı trafik videosunun yolu.")
    source.add_argument("--dataset", help="Dataset metadata CSV yolu.")
    parser.add_argument("--model", default="yolov8n.pt", help="YOLO model yolu.")
    parser.add_argument("--confidence", type=float, default=0.35, help="Tespit güven eşiği.")
    parser.add_argument("--line-y", type=int, default=None, help="Sayım çizgisi için Y konumu.")
    parser.add_argument("--max-frames", type=int, default=None, help="Hızlı demo için isteğe bağlı kare sınırı.")
    parser.add_argument("--wrong-way-direction", default="off", choices=["off", "split", "down", "up", "left", "right"])
    return parser


def _optional_int(value: str | None, fallback: int | None) -> int | None:
    if value is None or value.strip() == "":
        return fallback
    return int(value)


def _resolve_dataset_video(metadata_path: Path, video_name: str) -> Path:
    # CSV satırında genelde sadece video_name vardır.
    # Bu fonksiyon ham videoyu olası klasörlerde arar ve gerçek dosya yolunu bulur.
    # Komisyona: CSV kaynak bilgisini tutar, bu fonksiyon da o satırın bağlı olduğu ham video dosyasını bulur.
    dataset_root = metadata_path.parent.parent if metadata_path.parent.name.lower() == "annotations" else metadata_path.parent
    raw_dir = dataset_root / "raw_videos"
    raw_value = Path(video_name)
    candidates = [
        raw_value,
        raw_dir / raw_value.name,
        dataset_root / raw_value,
        metadata_path.parent / raw_value,
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"Dataset video not found for metadata row: {video_name}")


def _print_result(result) -> None:
    print("Analiz tamamlandı")
    print(f"Video: {result.video_name}")
    print(f"Toplam sayı: {result.total_count}")
    print(f"Sınıfa göre sayım: {result.counts}")
    print(f"Yoğunluk: {display_congestion(result.congestion_level)}")
    print(f"Potansiyel davranış olayları: {len(result.events)}")
    print(f"İşleme FPS: {result.average_processing_fps:.2f}")
    print(f"Çıktı videosu: {result.output_video}")
    print(f"JSON raporu: {result.json_report}")
    print(f"CSV raporu: {result.csv_report}")
    print(f"PDF raporu: {result.pdf_report}")
    print(f"HTML gösterge paneli: {result.html_report}")


def _write_dataset_summary(path: Path, rows: list[dict[str, object]]) -> None:
    # Toplu analizden sonra her video için özet CSV üretilir.
    # Bu dosya, beklenen label ile sistem çıktısını ve kaynak bilgisini tek tabloda karşılaştırmak için kullanılır.
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "video_name",
                "source_video",
                "scenario",
                "label",
                "description",
                "line_y",
                "max_frames",
                "wrong_way_direction",
                "source",
                "kaggle_dataset",
                "total_count",
                "congestion_level",
                "behavior_events",
                "behavior_classification",
                "risk_level",
                "diagnosis",
                "event_summary",
                "evidence_images",
                "output_video",
                "preview_image",
                "html_report",
                "json_report",
                "csv_report",
                "pdf_report",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)


def _file_uri(file_path: str | Path) -> str:
    relative = os.path.relpath(str(file_path), start=Path("reports"))
    return escape(relative.replace(os.sep, "/"))


def _display_event_name(event_type: str) -> str:
    labels = {
        "Wrong-way movement": "Potansiyel ters yön davranışı",
        "Sudden stop": "Potansiyel ani duruş davranışı",
        "Relative high-speed movement": "Potansiyel göreli yüksek hız davranışı",
        "Near collision / risky approach": "Potansiyel riskli yaklaşma",
        "Collision / bbox overlap": "Potansiyel çarpışma / kutu örtüşmesi",
    }
    return labels.get(event_type, event_type)


def _event_summary(events) -> str:
    if not events:
        return "Riskli davranış olayı tespit edilmedi"
    counts: dict[str, int] = {}
    for event in events:
        counts[event.event_type] = counts.get(event.event_type, 0) + 1
    return ", ".join(f"{_display_event_name(name)}: {count}" for name, count in sorted(counts.items()))


def _evidence_images(events) -> str:
    return "|".join(event.evidence_image for event in events if event.evidence_image)


def _diagnose_result(result) -> tuple[str, str]:
    # Tek karar noktası reports.classify_traffic_behavior fonksiyonudur.
    # Böylece CLI, HTML raporu ve veritabanı farklı Normal/Anormal sonucu üretmez.
    classification, label, reason = classify_traffic_behavior(result.congestion_level, result.events)
    return label, f"{classification}: {reason}"


def _write_dataset_dashboard(
    path: Path,
    metadata_path: Path,
    rows: list[dict[str, object]],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    total_videos = len(rows)
    total_count = sum(int(row["total_count"]) for row in rows)
    total_events = sum(int(row["behavior_events"]) for row in rows)
    event_videos = sum(1 for row in rows if int(row["behavior_events"]) > 0)
    dataset_sources = sorted({str(row.get("kaggle_dataset") or row.get("source") or "local") for row in rows})
    dataset_source_label = ", ".join(dataset_sources)

    case_cards = "\n".join(
        f"""
        <article class="case-card">
          <div class="case-top">
            <div>
              <span class="eyebrow">{escape(str(row["scenario"]))}</span>
              <h3>{escape(str(row["video_name"]))}</h3>
            </div>
            <span class="status {'alert' if int(row["behavior_events"]) > 0 else 'normal'}">
              {escape(str(row["behavior_events"]))} event
            </span>
          </div>
          <p>{escape(str(row["description"]))}</p>
          <div class="case-metrics">
            <div><span>Label</span><strong>{escape(str(row["label"]))}</strong></div>
            <div><span>Count</span><strong>{escape(str(row["total_count"]))}</strong></div>
            <div><span>Congestion</span><strong>{escape(str(row["congestion_level"]))}</strong></div>
          </div>
          <div class="actions">
            <a class="action" href="{_file_uri(row["source_video"])}">Raw Video</a>
            <a class="action primary" href="{_file_uri(row["html_report"])}">Open Analysis</a>
            <a class="action" href="{_file_uri(row["json_report"])}">JSON</a>
            <a class="action" href="{_file_uri(row["csv_report"])}">CSV</a>
          </div>
        </article>
        """
        for row in rows
    )

    metadata_rows = "\n".join(
        f"""
        <tr>
          <td>{escape(str(row["video_name"]))}</td>
          <td class="path">{escape(str(row["source_video"]))}</td>
          <td>{escape(str(row["scenario"]))}</td>
          <td>{escape(str(row["label"]))}</td>
          <td>{escape(str(row["line_y"]))}</td>
          <td>{escape(str(row["max_frames"]))}</td>
          <td>{escape(str(row["wrong_way_direction"]))}</td>
        </tr>
        """
        for row in rows
    )

    comparison_rows = "\n".join(
        f"""
        <tr>
          <td>{escape(str(row["video_name"]))}</td>
          <td>{escape(str(row["scenario"]))}</td>
          <td>{escape(str(row["label"]))}</td>
          <td>{escape(str(row["description"]))}</td>
          <td>{escape(str(row["total_count"]))}</td>
          <td>{escape(str(row["congestion_level"]))}</td>
          <td>{escape(str(row["behavior_events"]))}</td>
          <td><a class="action" href="{_file_uri(row["source_video"])}">Video</a></td>
          <td><a class="action primary" href="{_file_uri(row["html_report"])}">Report</a></td>
          <td><a class="action" href="{_file_uri(row["json_report"])}">JSON</a></td>
          <td><a class="action" href="{_file_uri(row["csv_report"])}">CSV</a></td>
        </tr>
        """
        for row in rows
    )

    html = f"""<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>TrafficVision AI - Dataset Analysis</title>
  <style>
    :root {{
      --bg: #f3f5f2;
      --surface: #ffffff;
      --surface-2: #f8faf7;
      --ink: #17211d;
      --muted: #65716c;
      --line: #d8dfd8;
      --accent: #087b72;
      --accent-strong: #045f59;
      --coral: #c95338;
      --green: #2f8f5b;
      --shadow: 0 18px 45px rgba(23, 33, 29, 0.10);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: "Segoe UI", Arial, sans-serif;
      line-height: 1.55;
    }}
    a {{ color: inherit; text-decoration: none; }}
    .hero {{
      background: var(--ink);
      color: #fff;
      border-bottom: 4px solid var(--accent);
    }}
    .wrap {{
      width: min(1240px, calc(100% - 40px));
      margin: 0 auto;
    }}
    .hero .wrap {{
      min-height: 330px;
      padding: 34px 0;
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: flex-start;
      flex-wrap: wrap;
    }}
    h1, h2, h3, p {{ margin-top: 0; }}
    h1 {{
      max-width: 760px;
      margin-bottom: 14px;
      font-size: 44px;
      line-height: 1.08;
    }}
    .hero p {{
      max-width: 760px;
      color: #d6e0dc;
      margin-bottom: 0;
      font-size: 17px;
    }}
    .brand {{
      display: inline-flex;
      align-items: center;
      gap: 10px;
      margin-bottom: 22px;
      color: #d6e0dc;
      font-weight: 700;
    }}
    .brand-mark {{
      width: 38px;
      height: 38px;
      border-radius: 8px;
      background: linear-gradient(135deg, var(--accent), var(--coral));
      display: grid;
      place-items: center;
      color: #fff;
    }}
    .hero-chip {{
      border: 1px solid rgba(255,255,255,.22);
      border-radius: 999px;
      padding: 8px 12px;
      color: #d6e0dc;
      font-size: 13px;
    }}
    main {{ padding: 0 0 42px; }}
    .summary {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 14px;
      margin-top: -62px;
      margin-bottom: 22px;
    }}
    .metric, .panel, .case-card {{
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
    }}
    .metric {{
      padding: 18px;
    }}
    .metric span, .case-metrics span, .eyebrow {{
      display: block;
      color: var(--muted);
      font-size: 13px;
      margin-bottom: 6px;
    }}
    .metric strong {{
      font-size: 30px;
      line-height: 1;
    }}
    .section-head {{
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: end;
      margin: 22px 0 12px;
    }}
    .section-head h2 {{ margin-bottom: 2px; }}
    .section-head p {{ color: var(--muted); margin-bottom: 0; }}
    .dataset-context {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
      margin-bottom: 22px;
    }}
    .panel {{ padding: 18px; }}
    .panel p {{ color: var(--muted); margin-bottom: 8px; }}
    .case-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 14px;
      margin-bottom: 22px;
    }}
    .case-card {{ padding: 18px; }}
    .case-top {{
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 14px;
      margin-bottom: 10px;
    }}
    .case-card h3 {{ margin: 0; font-size: 22px; }}
    .case-card p {{ color: var(--muted); min-height: 48px; }}
    .status {{
      border-radius: 999px;
      padding: 6px 10px;
      background: #edf5f2;
      color: var(--accent-strong);
      font-size: 13px;
      font-weight: 800;
      white-space: nowrap;
    }}
    .status.alert {{ background: #fff1eb; color: var(--coral); }}
    .case-metrics {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
      margin: 16px 0;
    }}
    .case-metrics div {{
      background: var(--surface-2);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
    }}
    .case-metrics strong {{
      display: block;
      overflow-wrap: anywhere;
      font-size: 15px;
    }}
    .actions {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }}
    .action {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 36px;
      padding: 7px 11px;
      border: 1px solid var(--line);
      border-radius: 7px;
      background: var(--surface-2);
      white-space: nowrap;
      font-weight: 700;
      font-size: 13px;
    }}
    .action.primary {{
      background: var(--accent);
      border-color: var(--accent);
      color: #fff;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      overflow: hidden;
      border-radius: 8px;
    }}
    th, td {{
      text-align: left;
      padding: 10px;
      border-bottom: 1px solid var(--line);
      vertical-align: top;
      font-size: 13px;
    }}
    th {{
      background: #f4f7f3;
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
    }}
    tr:last-child td {{ border-bottom: 0; }}
    .path {{
      direction: ltr;
      text-align: left;
      color: var(--muted);
      overflow-wrap: anywhere;
      font-family: Consolas, "Courier New", monospace;
      font-size: 12px;
    }}
    .note {{
      border-left: 4px solid var(--accent);
      color: var(--muted);
      margin-top: 18px;
    }}
    @media (max-width: 860px) {{
      h1 {{ font-size: 33px; }}
      .summary, .dataset-context, .case-grid {{ grid-template-columns: 1fr; }}
      .panel {{ overflow-x: auto; }}
    }}
  </style>
</head>
<body>
  <header class="hero">
    <div class="wrap">
      <div>
        <div class="brand"><span class="brand-mark">TV</span><span>TrafficVision AI</span></div>
        <h1>Dataset tabanlı trafik davranışı analizi.</h1>
        <p>Bu panel, veri setindeki kayıtlı trafik videolarını tek ekranda karşılaştırır: sayım, yoğunluk ve potansiyel davranış olayları her video için ayrı raporlanır.</p>
      </div>
      <div class="hero-chip">YOLOv8 + Tracking + Behavior Analysis</div>
    </div>
  </header>
  <main class="wrap">
    <section class="summary">
      <div class="metric"><span>Dataset videosu</span><strong>{total_videos}</strong></div>
      <div class="metric"><span>Toplam sayılan araç</span><strong>{total_count}</strong></div>
      <div class="metric"><span>Potansiyel davranış olayı</span><strong>{total_events}</strong></div>
      <div class="metric"><span>Olay içeren video</span><strong>{event_videos}</strong></div>
    </section>

    <section class="dataset-context">
      <div class="panel">
        <h2>Veri Seti Kapsamı</h2>
        <p>Dataset, farklı trafik senaryolarını temsil eden kayıtlı videolardan ve her video için metadata bilgisinden oluşur.</p>
        <p><strong>Kaynak:</strong> {escape(dataset_source_label)}</p>
        <p class="path">Metadata: {escape(str(metadata_path))}</p>
      </div>
      <div class="panel">
        <h2>Akademik Konumlandırma</h2>
        <p>YOLO hazır ön-eğitimli algılama modeli olarak kullanılır. Dataset, modeli eğitmek için değil; sistemi test etmek, senaryoları karşılaştırmak ve çıktıları değerlendirmek için kullanılır.</p>
      </div>
    </section>

    <div class="section-head">
      <div>
        <h2>Video Bazlı Analiz Sonuçları</h2>
        <p>Her kart bir dataset videosunun analiz sonucunu ve çıktı bağlantılarını gösterir.</p>
      </div>
    </div>
    <section class="case-grid">
      {case_cards}
    </section>

    <section class="panel">
      <h2>Karşılaştırma Tablosu</h2>
      <table>
        <thead>
          <tr>
            <th>Video</th>
            <th>Scenario</th>
            <th>Label</th>
            <th>Description</th>
            <th>Count</th>
            <th>Congestion</th>
            <th>Events</th>
            <th>Raw Video</th>
            <th>Video Report</th>
            <th>JSON</th>
            <th>CSV</th>
          </tr>
        </thead>
        <tbody>{comparison_rows}</tbody>
      </table>
    </section>

    <section class="panel">
      <h2>Metadata Tablosu</h2>
      <table>
        <thead>
          <tr>
            <th>Video</th>
            <th>Path</th>
            <th>Scenario</th>
            <th>Label</th>
            <th>Line Y</th>
            <th>Max Frames</th>
            <th>Wrong-way Direction</th>
          </tr>
        </thead>
        <tbody>{metadata_rows}</tbody>
      </table>
    </section>

    <section class="panel note">
      <p>YOLO hazır ön-eğitimli model olarak kullanılmıştır. Dataset, sistemi test etmek, farklı trafik senaryolarını analiz etmek ve çıktıları karşılaştırmak için kullanılır.</p>
    </section>
  </main>
</body>
</html>
"""
    path.write_text(html, encoding="utf-8")


def _write_dataset_dashboard(
    path: Path,
    metadata_path: Path,
    rows: list[dict[str, object]],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    total_videos = len(rows)
    total_count = sum(int(row["total_count"]) for row in rows)
    total_events = sum(int(row["behavior_events"]) for row in rows)
    anormal_count = sum(1 for row in rows if str(row["behavior_classification"]) == "Anormal")
    normal_count = total_videos - anormal_count
    dataset_sources = sorted({str(row.get("kaggle_dataset") or row.get("source") or "local") for row in rows})
    dataset_source_label = ", ".join(dataset_sources)
    normal_pct = int((normal_count / max(total_videos, 1)) * 100)
    risk_label = "HIGH RISK" if anormal_count >= normal_count and anormal_count else "MEDIUM RISK" if anormal_count else "LOW RISK"
    risk_class_name = "danger" if risk_label == "HIGH RISK" else "watch" if risk_label == "MEDIUM RISK" else "clear"

    event_type_labels = [
        ("Potansiyel ani duruş", "Sudden Stop"),
        ("Potansiyel ters yön", "Wrong Way"),
        ("Potansiyel riskli yaklaşma", "Near Collision"),
        ("Potansiyel göreli yüksek hız", "Relative Speed"),
        ("Yoğun trafik", "Congestion"),
    ]
    event_type_rows: list[str] = []
    for source_label, display_label in event_type_labels:
        count = sum(1 for row in rows if source_label in str(row.get("event_summary", "")))
        width = max(4, int((count / max(total_events, 1)) * 100)) if count else 4
        event_type_rows.append(
            f"""
            <div class="bar-row">
              <span>{escape(display_label)}</span>
              <div class="bar-track"><div class="bar-fill" style="width:{width}%"></div></div>
              <strong>{count}</strong>
            </div>
            """
        )
    event_chart = "\n".join(event_type_rows)

    def risk_class(value: object) -> str:
        text = str(value).lower()
        if "anormal" in text:
            return "danger"
        return "clear"

    def row_risk_level(row: dict[str, object]) -> str:
        event_count = int(row.get("behavior_events") or 0)
        summary = str(row.get("event_summary", "")).lower()
        classification = str(row.get("behavior_classification", "")).lower()
        if "anormal" not in classification:
            return "LOW"
        if "riskli yaklaşma" in summary or "ters yön" in summary or event_count >= 3:
            return "HIGH"
        return "MEDIUM"

    def row_risk_score(row: dict[str, object]) -> int:
        event_count = int(row.get("behavior_events") or 0)
        level = row_risk_level(row)
        if level == "HIGH":
            return min(96, 78 + event_count * 4)
        if level == "MEDIUM":
            return min(84, 58 + event_count * 8)
        return 18

    case_cards = "\n".join(
        f"""
        <article class="case-card">
          <a class="case-media" href="{_file_uri(row["html_report"])}">
            <img src="{_file_uri(row["preview_image"])}" alt="{escape(str(row["video_name"]))} analiz önizlemesi">
          </a>
          <div class="case-body">
            <div class="case-top">
              <div>
                <span class="eyebrow">{escape(str(row["scenario"]))}</span>
                <h3>{escape(str(row["video_name"]))}</h3>
              </div>
              <span class="status {risk_class(row["behavior_classification"])}">{escape(str(row["behavior_classification"]))}</span>
            </div>
            <p class="diagnosis">{escape(str(row["diagnosis"]))}</p>
            <div class="case-metrics">
              <div><span>Nesne</span><strong>{escape(str(row["total_count"]))}</strong></div>
              <div><span>Trafik</span><strong>{escape(str(row["congestion_level"]))}</strong></div>
              <div><span>Risk</span><strong>{row_risk_level(row)}</strong></div>
              <div><span>Risk Score</span><strong>{row_risk_score(row)}%</strong></div>
            </div>
            <div class="finding">
              <span>Sistem bulgusu</span>
              <strong>{escape(str(row["event_summary"]))}</strong>
            </div>
            <div class="actions">
              <a class="action primary" href="{_file_uri(row["html_report"])}">Analizi Aç</a>
              <a class="action" href="{_file_uri(row["output_video"])}">Analiz Videosu</a>
              <a class="action" href="{_file_uri(row["source_video"])}">Ham Video</a>
              <a class="action" href="{_file_uri(row["json_report"])}">JSON</a>
            </div>
          </div>
        </article>
        """
        for row in rows
    )

    comparison_rows = "\n".join(
        f"""
        <tr>
          <td>{escape(str(row["video_name"]))}</td>
          <td>{escape(str(row["behavior_classification"]))}</td>
          <td>{escape(str(row["diagnosis"]))}</td>
          <td>{escape(str(row["total_count"]))}</td>
          <td>{escape(str(row["congestion_level"]))}</td>
          <td>{escape(str(row["behavior_events"]))}</td>
          <td>{row_risk_level(row)}</td>
          <td>{row_risk_score(row)}%</td>
          <td>{escape(str(row["event_summary"]))}</td>
          <td><a class="table-link" href="{_file_uri(row["html_report"])}">report</a></td>
          <td><a class="table-link" href="{_file_uri(row["output_video"])}">video</a></td>
        </tr>
        """
        for row in rows
    )

    evidence_items: list[str] = []
    for row in rows:
        for image_path in str(row.get("evidence_images", "")).split("|"):
            if not image_path:
                continue
            if not Path(image_path).exists():
                continue
            evidence_items.append(
                f"""
                <article class="evidence">
                  <a href="{_file_uri(image_path)}"><img src="{_file_uri(image_path)}" alt="{escape(str(row["video_name"]))} evidence"></a>
                  <div>
                    <span>{escape(str(row["video_name"]))}</span>
                    <strong>{escape(str(row["event_summary"]))}</strong>
                  </div>
                </article>
                """
            )
    evidence_gallery = "\n".join(evidence_items) or """
        <div class="empty-state">
          <strong>No event evidence generated</strong>
          <span>The analyzed videos did not contain behavior events that require visual evidence.</span>
        </div>
    """

    metadata_rows = "\n".join(
        f"""
        <tr>
          <td>{escape(str(row["video_name"]))}</td>
          <td class="path">{escape(str(row["source_video"]))}</td>
          <td>{escape(str(row["source"]))}</td>
          <td>{escape(str(row["kaggle_dataset"]))}</td>
          <td>{escape(str(row["line_y"])) or "auto"}</td>
          <td>{escape(str(row["max_frames"]))}</td>
        </tr>
        """
        for row in rows
    )

    html = f"""<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>TrafficVision AI İzleme Paneli</title>
  <style>
    :root {{
      --bg: #eef1ed;
      --surface: #ffffff;
      --surface-2: #f7faf8;
      --ink: #17211d;
      --muted: #65716c;
      --line: #d8dfd8;
      --accent: #087b72;
      --accent-strong: #045f59;
      --danger: #c95338;
      --warn: #c9931e;
      --ok: #2f8f5b;
      --shadow: 0 18px 45px rgba(23, 33, 29, 0.10);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: "Segoe UI", Arial, sans-serif;
      line-height: 1.55;
    }}
    a {{ color: inherit; text-decoration: none; }}
    .shell {{ width: min(1280px, calc(100% - 40px)); margin: 0 auto; }}
    .topbar {{
      background: #111a16;
      color: #fff;
      border-bottom: 4px solid var(--accent);
    }}
    .topbar .shell {{
      min-height: 74px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 18px;
    }}
    .brand {{ display: flex; align-items: center; gap: 12px; }}
    .brand-mark {{
      width: 42px;
      height: 42px;
      border-radius: 8px;
      background: linear-gradient(135deg, var(--accent), var(--danger));
      display: grid;
      place-items: center;
      font-weight: 900;
    }}
    .brand h1 {{ margin: 0; font-size: 22px; line-height: 1.1; }}
    .brand span {{ color: #cbd8d2; font-size: 13px; }}
    .run-chip {{
      border: 1px solid rgba(255,255,255,.22);
      border-radius: 999px;
      padding: 8px 12px;
      color: #dbe6e1;
      font-size: 13px;
    }}
    .hero {{
      padding: 30px 0 86px;
      background: #111a16;
      color: #fff;
    }}
    .hero-inner {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) 270px;
      gap: 18px;
      align-items: stretch;
    }}
    .hero h2 {{
      max-width: 820px;
      margin: 0 0 12px;
      font-size: 44px;
      line-height: 1.08;
    }}
    .hero p {{
      max-width: 820px;
      margin: 0;
      color: #d6e0dc;
      font-size: 17px;
    }}
    .risk-card {{
      border-radius: 8px;
      padding: 18px;
      display: grid;
      align-content: space-between;
      min-height: 180px;
    }}
    .risk-card.clear {{ background: linear-gradient(135deg, #135c3a, #2f8f5b); }}
    .risk-card.watch {{ background: linear-gradient(135deg, #775317, #c8901a); }}
    .risk-card.danger {{ background: linear-gradient(135deg, #7d1f16, #c94f37); }}
    .risk-card span {{ color: rgba(255,255,255,.74); font-size: 12px; font-weight: 850; }}
    .risk-card strong {{ display: block; margin-top: 8px; font-size: 33px; line-height: 1; }}
    main {{ padding-bottom: 44px; }}
    .metrics {{
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 14px;
      margin-top: -54px;
      margin-bottom: 22px;
    }}
    .metric, .panel, .case-card {{
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
    }}
    .metric {{ padding: 18px; min-height: 118px; }}
    .metric span, .eyebrow, .case-metrics span, .finding span {{
      display: block;
      color: var(--muted);
      font-size: 13px;
      margin-bottom: 6px;
    }}
    .metric strong {{ display: block; font-size: 31px; line-height: 1.05; }}
    .metric.blue strong {{ color: #1677c7; }}
    .metric.orange strong {{ color: var(--warn); }}
    .metric.green strong {{ color: var(--ok); }}
    .metric.red strong {{ color: var(--danger); }}
    .charts {{
      display: grid;
      grid-template-columns: .9fr 1.1fr;
      gap: 14px;
      margin-bottom: 22px;
    }}
    .chart-wrap {{
      display: grid;
      grid-template-columns: 150px minmax(0, 1fr);
      align-items: center;
      gap: 16px;
    }}
    .pie-chart {{
      width: 140px;
      height: 140px;
      border-radius: 50%;
      background: conic-gradient(var(--ok) 0 {normal_pct}%, var(--danger) {normal_pct}% 100%);
      position: relative;
      box-shadow: inset 0 0 0 1px var(--line);
    }}
    .pie-chart::after {{
      content: "";
      position: absolute;
      inset: 34px;
      border-radius: 50%;
      background: var(--surface);
    }}
    .legend-row {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      padding: 9px 0;
      border-bottom: 1px solid var(--line);
    }}
    .legend-row:last-child {{ border-bottom: 0; }}
    .dot {{
      display: inline-block;
      width: 10px;
      height: 10px;
      border-radius: 50%;
      margin-right: 7px;
    }}
    .dot.green {{ background: var(--ok); }}
    .dot.red {{ background: var(--danger); }}
    .bar-list {{ display: grid; gap: 11px; }}
    .bar-row {{
      display: grid;
      grid-template-columns: 145px minmax(0, 1fr) 36px;
      gap: 10px;
      align-items: center;
    }}
    .bar-track {{
      height: 11px;
      border-radius: 999px;
      background: #e4ebe6;
      overflow: hidden;
    }}
    .bar-fill {{
      height: 100%;
      border-radius: inherit;
      background: linear-gradient(90deg, var(--accent), var(--warn));
    }}
    .context {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
      margin-bottom: 22px;
    }}
    .panel {{ padding: 18px; }}
    .panel h3, .section-head h3 {{ margin: 0 0 6px; font-size: 24px; }}
    .panel p, .section-head p {{ color: var(--muted); margin: 0; }}
    .section-head {{ margin: 24px 0 12px; }}
    .case-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
      margin-bottom: 24px;
    }}
    .case-card {{ overflow: hidden; }}
    .case-media {{
      display: block;
      height: 220px;
      background: #d9dfda;
      border-bottom: 1px solid var(--line);
    }}
    .case-media img {{
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }}
    .case-body {{ padding: 18px; }}
    .case-top {{
      display: flex;
      justify-content: space-between;
      gap: 14px;
      align-items: flex-start;
      margin-bottom: 10px;
    }}
    .case-top h3 {{
      margin: 0;
      font-size: 21px;
      overflow-wrap: anywhere;
    }}
    .status {{
      border-radius: 999px;
      padding: 7px 10px;
      font-size: 12px;
      font-weight: 900;
      white-space: nowrap;
    }}
    .status.clear {{ background: #edf7f1; color: var(--ok); }}
    .status.watch {{ background: #fff7e5; color: var(--warn); }}
    .status.danger {{ background: #fff1eb; color: var(--danger); }}
    .diagnosis {{ color: var(--ink); font-weight: 700; margin-bottom: 14px; }}
    .case-metrics {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 12px;
    }}
    .case-metrics div, .finding {{
      background: var(--surface-2);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
    }}
    .case-metrics strong, .finding strong {{ display: block; overflow-wrap: anywhere; }}
    .actions {{ display: flex; gap: 8px; flex-wrap: wrap; margin-top: 14px; }}
    .action {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 36px;
      padding: 7px 11px;
      border: 1px solid var(--line);
      border-radius: 7px;
      background: var(--surface-2);
      font-weight: 750;
      font-size: 13px;
      white-space: nowrap;
    }}
    .action.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
    .evidence-grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
    }}
    .evidence {{
      border: 1px solid var(--line);
      border-radius: 8px;
      overflow: hidden;
      background: var(--surface);
    }}
    .evidence img {{
      width: 100%;
      height: 230px;
      object-fit: contain;
      display: block;
      background: #111a16;
    }}
    .evidence div {{ padding: 11px; }}
    .evidence span {{ display: block; color: var(--muted); font-size: 12px; margin-bottom: 4px; }}
    .empty-state {{
      border: 1px dashed var(--line);
      border-radius: 8px;
      padding: 18px;
      color: var(--muted);
      background: var(--surface-2);
    }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{
      text-align: left;
      padding: 10px;
      border-bottom: 1px solid var(--line);
      vertical-align: top;
      font-size: 13px;
    }}
    th {{
      background: #f4f7f3;
      color: var(--muted);
      text-transform: uppercase;
      font-size: 12px;
    }}
    .table-link {{ color: var(--accent-strong); font-weight: 800; }}
    .path {{
      direction: ltr;
      text-align: left;
      color: var(--muted);
      overflow-wrap: anywhere;
      font-family: Consolas, "Courier New", monospace;
      font-size: 12px;
    }}
    @media (max-width: 960px) {{
      .metrics, .context, .case-grid, .evidence-grid, .hero-inner, .charts, .chart-wrap {{ grid-template-columns: 1fr; }}
      .hero h2 {{ font-size: 34px; }}
      .panel {{ overflow-x: auto; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="shell">
      <div class="brand">
        <div class="brand-mark">TV</div>
        <div><h1>TrafficVision AI</h1><span>Trafik davranışı izleme paneli</span></div>
      </div>
    </div>
  </header>
  <section class="hero">
    <div class="shell hero-inner">
      <div>
        <h2>TrafficVision AI Monitoring Console</h2>
        <p>Dataset, analiz çalışmaları, davranış olayları, normal/anormal kararları ve kanıt raporları tek izleme panelinde toplanır.</p>
      </div>
      <div class="risk-card {risk_class_name}">
        <div>
          <span>SYSTEM STATUS</span>
          <strong>{risk_label}</strong>
        </div>
        <p>{total_events} behavior event, {anormal_count} abnormal case</p>
      </div>
    </div>
  </section>
  <main class="shell">
    <section class="metrics">
      <div class="metric blue"><span>Dataset Videos</span><strong>{total_videos}</strong></div>
      <div class="metric blue"><span>Detected Objects</span><strong>{total_count}</strong></div>
      <div class="metric orange"><span>Behavior Events</span><strong>{total_events}</strong></div>
      <div class="metric green"><span>Normal Cases</span><strong>{normal_count}</strong></div>
      <div class="metric red"><span>Abnormal Cases</span><strong>{anormal_count}</strong></div>
    </section>

    <section class="charts">
      <div class="panel">
        <h3>Normal vs Anormal</h3>
        <div class="chart-wrap">
          <div class="pie-chart"></div>
          <div>
            <div class="legend-row"><span><i class="dot green"></i>Normal Cases</span><strong>{normal_count}</strong></div>
            <div class="legend-row"><span><i class="dot red"></i>Abnormal Cases</span><strong>{anormal_count}</strong></div>
          </div>
        </div>
      </div>
      <div class="panel">
        <h3>Event Types</h3>
        <div class="bar-list">{event_chart}</div>
      </div>
    </section>

    <section class="context">
      <div class="panel">
        <h3>Veri Seti Kaynağı</h3>
        <p><strong>{escape(dataset_source_label)}</strong></p>
        <p class="path">Metadata: {escape(str(metadata_path))}</p>
      </div>
      <div class="panel">
        <h3>Normal / Anormal Mantığı</h3>
        <p>Normal davranış; ters yön, ani duruş, göreli yüksek hız, riskli yaklaşma veya yoğun trafik göstergesi bulunmadığı anlamına gelir. Anormal davranış ise bu zamansal göstergelerden en az birinin inceleme gerektirdiğini belirtir.</p>
      </div>
    </section>

    <div class="section-head">
      <h3>Video Teşhisi</h3>
      <p>Her kart; önizleme karesi, teşhis, sistem bulgusu ve çıktı bağlantılarıyla bir analiz videosunu gösterir.</p>
    </div>
    <section class="case-grid">{case_cards}</section>

    <div class="section-head">
      <h3>Kanıt Galerisi</h3>
    </div>
    <section class="evidence-grid">{evidence_gallery}</section>

    <div class="section-head">
      <h3>İşlem Tablosu</h3>
      <p>İşlenen tüm videolar için kompakt karşılaştırma.</p>
    </div>
    <section class="panel">
      <table>
        <thead>
          <tr>
            <th>Video</th>
            <th>Sınıf</th>
            <th>Teşhis</th>
            <th>Sayı</th>
            <th>Yoğunluk</th>
            <th>Olay</th>
            <th>Risk</th>
            <th>Risk Score</th>
            <th>Bulgu</th>
            <th>Rapor</th>
            <th>Video</th>
          </tr>
        </thead>
        <tbody>{comparison_rows}</tbody>
      </table>
    </section>

    <div class="section-head">
      <h3>Veri Seti Metadata</h3>
      <p>Teknik veri kaynağı bilgisi ve işleme ayarları.</p>
    </div>
    <section class="panel">
      <table>
        <thead>
          <tr><th>Video</th><th>Yol</th><th>Kaynak</th><th>Kaggle Veri Seti</th><th>Çizgi Y</th><th>Maks. Kare</th></tr>
        </thead>
        <tbody>{metadata_rows}</tbody>
      </table>
    </section>
  </main>
</body>
</html>
"""
    path.write_text(html, encoding="utf-8")


def analyze_single_video(args) -> None:
    # Tek video demo modu: kullanıcı bir video verir, sistem analiz edip çıktıları reports/outputs altında üretir.
    config = AnalyzerConfig(
        model_path=args.model,
        confidence=args.confidence,
        wrong_way_direction=args.wrong_way_direction,
    )
    analyzer = TrafficVideoAnalyzer(config)
    result = analyzer.analyze(Path(args.video), line_y=args.line_y, max_frames=args.max_frames)
    _print_result(result)


def analyze_dataset(args) -> None:
    # Dataset modu: final savunmadaki CSV buradan okunur.
    # CSV içindeki her satır bir video senaryosunu temsil eder: label, scenario, source ve beklenen kanıt bilgisi.
    metadata_path = Path(args.dataset)
    if not metadata_path.exists():
        raise FileNotFoundError(f"Dataset metadata not found: {metadata_path}")

    # DictReader, CSV başlıklarını kolon adı yapar.
    # Örneğin row["label"], row["source_dataset"], row["kaggle_dataset"] alanları buradan gelir.
    with metadata_path.open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))

    if not rows:
        raise ValueError(f"Dataset metadata is empty: {metadata_path}")

    summary_rows: list[dict[str, object]] = []
    print(f"Dataset analizi başladı: {metadata_path}")
    print(f"Video sayısı: {len(rows)}")

    for index, row in enumerate(rows, start=1):
        # Her CSV satırı için ham video bulunur, satırdaki ayarlar okunur ve aynı analiz motoru çalıştırılır.
        video_name = row.get("video_path") or row.get("video_name") or ""
        video_path = _resolve_dataset_video(metadata_path, video_name)
        wrong_way_direction = row.get("wrong_way_direction") or args.wrong_way_direction
        line_y = _optional_int(row.get("line_y"), args.line_y)
        max_frames = _optional_int(row.get("max_frames"), args.max_frames)

        print("")
        print(f"[{index}/{len(rows)}] Video işleniyor: {video_path}")
        config = AnalyzerConfig(
            model_path=args.model,
            confidence=args.confidence,
            wrong_way_direction=wrong_way_direction,
        )
        analyzer = TrafficVideoAnalyzer(config)
        result = analyzer.analyze(video_path, line_y=line_y, max_frames=max_frames)
        _print_result(result)
        behavior_classification, diagnosis = _diagnose_result(result)

        # CSV'deki kaynak bilgisi korunur: source ve kaggle_dataset alanları dataset dashboard'da gösterilir.
        # Böylece "bu video nereden geldi?" sorusunda ham video yolu ve kaynak satırı birlikte açıklanabilir.
        summary_rows.append(
            {
                "video_name": result.video_name,
                "source_video": str(video_path),
                "scenario": row.get("scenario", ""),
                "label": row.get("label", ""),
                "description": row.get("description", ""),
                "line_y": line_y if line_y is not None else "",
                "max_frames": max_frames if max_frames is not None else "",
                "wrong_way_direction": wrong_way_direction,
                "source": row.get("source", "local"),
                "kaggle_dataset": row.get("kaggle_dataset", ""),
                "total_count": result.total_count,
                "congestion_level": display_congestion(result.congestion_level),
                "behavior_events": len(result.events),
                "behavior_classification": behavior_classification,
                "risk_level": behavior_classification,
                "diagnosis": diagnosis,
                "event_summary": _event_summary(result.events),
                "evidence_images": _evidence_images(result.events),
                "output_video": result.output_video,
                "preview_image": result.preview_image,
                "html_report": result.html_report,
                "json_report": result.json_report,
                "csv_report": result.csv_report,
                "pdf_report": result.pdf_report,
            }
        )

    summary_path = Path("reports") / "dataset_summary.csv"
    dashboard_path = Path("reports") / "dataset_dashboard.html"
    # Dataset özet CSV'si ve dataset dashboard, toplu savunma ekranını oluşturur.
    _write_dataset_summary(summary_path, summary_rows)
    _write_dataset_dashboard(dashboard_path, metadata_path, summary_rows)
    print("")
    print("Dataset analizi tamamlandı")
    print(f"Dataset özet raporu: {summary_path}")
    print(f"Dataset dashboard: {dashboard_path}")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args()

    if args.dataset:
        analyze_dataset(args)
    else:
        analyze_single_video(args)
