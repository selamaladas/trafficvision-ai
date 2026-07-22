import csv
from collections import Counter
from dataclasses import asdict
from html import escape
import json
import os
from pathlib import Path
from typing import Dict, Iterable

from traffic_ai.types import TrafficEvent, TrafficSnapshot


EVENT_LABELS = {
    "Wrong-way movement": "Potansiyel ters yön davranışı",
    "Sudden stop": "Potansiyel ani duruş davranışı",
    "Relative high-speed movement": "Potansiyel göreli yüksek hız davranışı",
    "Near collision / risky approach": "Potansiyel riskli yaklaşma",
    "Collision / bbox overlap": "Potansiyel çarpışma / kutu örtüşmesi",
}

CONGESTION_LABELS = {
    "Unknown": "Bilinmiyor",
    "Light traffic": "Hafif trafik",
    "Moderate congestion": "Orta yoğunluk",
    "Heavy congestion": "Yoğun trafik",
}

CLASS_LABELS = {
    "car": "Araba",
    "bus": "Otobüs",
    "truck": "Kamyon",
    "motorcycle": "Motosiklet",
    "bicycle": "Bisiklet",
    "person": "Yaya",
}


def _display_event_type(event_type: str) -> str:
    return EVENT_LABELS.get(event_type, event_type)


def _display_congestion_level(level: str) -> str:
    return CONGESTION_LABELS.get(level, level)


def _display_class_name(class_name: str) -> str:
    return CLASS_LABELS.get(class_name, class_name)


def classify_traffic_behavior(congestion_level: str, events: Iterable[TrafficEvent]) -> tuple[str, str, str]:
    events = list(events)
    decision_events = _classification_events(events)
    if decision_events:
        event_counts = Counter(event.event_type for event in decision_events)
        reasons = ", ".join(
            f"{_display_event_type(event_type)}: {count}"
            for event_type, count in sorted(event_counts.items())
        )
        return "Anormal trafik davranışı", "Anormal", reasons
    if events:
        candidate_counts = Counter(event.event_type for event in events)
        reasons = ", ".join(
            f"{_display_event_type(event_type)}: {count}"
            for event_type, count in sorted(candidate_counts.items())
        )
        return (
            "Normal trafik davranışı",
            "Normal",
            f"Düşük güvenli inceleme adayı var ancak anormal karar eşiğini geçmedi: {reasons}",
        )
    if congestion_level == "Heavy congestion":
        return "Normal trafik davranışı", "Normal", "Yoğun trafik var ancak anormal hareket olayı yok"
    if congestion_level == "Moderate congestion":
        return "Normal trafik davranışı", "Normal", "Orta yoğunluk var ancak anormal hareket olayı yok"
    return "Normal trafik davranışı", "Normal", "Anormal hareket olayı tespit edilmedi"


def _classification_events(events: Iterable[TrafficEvent]) -> list[TrafficEvent]:
    events = list(events)
    counts = Counter(event.event_type for event in events)
    return [
        event
        for event in events
        if _is_classification_event(event, counts[event.event_type])
    ]


def _is_classification_event(event: TrafficEvent, same_type_count: int) -> bool:
    event_type = event.event_type
    risk_score = int(getattr(event, "risk_score", 0) or 0)
    confidence = float(getattr(event, "confidence_score", 0.0) or 0.0)
    risk_level = str(getattr(event, "risk_level", "") or "").lower()

    if event_type == "Wrong-way movement":
        return risk_score >= 88 and confidence >= 76.0
    if event_type == "Collision / bbox overlap":
        return risk_score >= 92 and confidence >= 76.0
    if event_type == "Near collision / risky approach":
        return risk_score >= 84 and confidence >= 78.0
    if event_type == "Sudden stop":
        return risk_score >= 88 and confidence >= 80.0
    if event_type == "Relative high-speed movement":
        return same_type_count >= 2 and risk_score >= 90 and confidence >= 82.0
    return risk_level in {"critical", "kritik"} or (risk_score >= 90 and confidence >= 82.0)


def _display_event_description(event: TrafficEvent) -> str:
    class_name = _display_class_name(event.class_name).lower()
    if event.event_type == "Wrong-way movement":
        if "dx=" in event.description and "dy=" in event.description:
            return f"{class_name} #{event.track_id} normal şerit yönünden farklı bir hareket deseni gösterdi: {event.description}"
        return f"{class_name} #{event.track_id} beklenen trafik akışından farklı bir hareket deseni gösterdi"
    if event.event_type == "Sudden stop":
        return f"{class_name} #{event.track_id} hareket halindeyken belirgin bir durma deseni gösterdi"
    if event.event_type == "Relative high-speed movement":
        return f"{class_name} #{event.track_id} sahnedeki diğer araçlara göre daha yüksek piksel hareketi gösterdi: {event.description}"
    if event.event_type == "Near collision / risky approach":
        return f"{class_name} #{event.track_id} başka bir takip edilen araçla zaman içinde riskli biçimde yakınlaştı: {event.description}"
    if event.event_type == "Collision / bbox overlap":
        return f"{class_name} #{event.track_id} başka bir takip edilen araçla aynı karede belirgin biçimde örtüştü: {event.description}"
    return event.description


def _event_evidence_link(event: TrafficEvent, uri_builder) -> str:
    if not event.evidence_image or not Path(event.evidence_image).exists():
        return '<span class="muted">Kaydedilmedi</span>'
    return f'<a class="table-link" href="{uri_builder(event.evidence_image)}">Kareyi aç</a>'


def _event_evidence_card(event: TrafficEvent, uri_builder) -> str:
    image_uri = uri_builder(event.evidence_image)
    return f"""
        <article class="evidence-card">
          <a href="{image_uri}">
            <img src="{image_uri}" alt="{escape(_display_event_type(event.event_type))} kanıt karesi, takip {event.track_id}">
          </a>
          <div>
            <span>{escape(_display_event_type(event.event_type))}</span>
            <strong>Takip #{event.track_id}, {event.time_seconds:.2f}. saniye</strong>
            <p>{escape(_display_event_description(event))}</p>
          </div>
        </article>
    """


def _event_detail_cards(events: Iterable[TrafficEvent], uri_builder) -> str:
    events = list(events)
    if not events:
        return """
        <article class="explain-card wide">
          <b>0</b>
          <strong>Normal trafik davranışı</strong>
          <p><b>Araç ne yaptı?</b> Belirli bir araç sorumlu değildir.</p>
          <p><b>Normal davranış:</b> Araçlar beklenen trafik akışı içinde ilerledi.</p>
          <p><b>Neden anormal değil?</b> Ters yön, ani duruş, riskli yaklaşma veya göreli yüksek hız olayı tespit edilmedi.</p>
        </article>
        """

    cards: list[str] = []
    for index, event in enumerate(events, start=1):
        detail = _event_detail(event)
        evidence = (
            f'<a class="table-link" href="{uri_builder(event.evidence_image)}">kanıt karesini aç</a>'
            if event.evidence_image and Path(event.evidence_image).exists()
            else '<span class="muted">Kanıt karesi yok</span>'
        )
        cards.append(
            f"""
            <article class="explain-card wide">
              <b>{index}</b>
              <strong>{escape(detail["title"])}</strong>
              <p><b>Zaman:</b> {event.time_seconds:.2f} sn</p>
              <p><b>Araç ne yaptı?</b> {escape(detail["vehicle"])}</p>
              <p><b>Normal davranış:</b> {escape(detail["normal"])}</p>
              <p><b>Neden inceleme adayı?</b> {escape(detail["abnormal"])}</p>
              <p><b>Nerede?</b> {escape(detail["location"])}</p>
              <p><b>Kanıt:</b> {evidence}</p>
            </article>
            """
        )
    return "\n".join(cards)


def _event_detail(event: TrafficEvent) -> dict[str, str]:
    class_name = _display_class_name(event.class_name)
    pair_text = _paired_track_text(event)
    if event.event_type == "Near collision / risky approach":
        return {
            "title": "Riskli yaklaşma / çarpışma riski",
            "vehicle": f"{class_name} #{event.track_id}{pair_text} kısa sürede birbirine fazla yaklaştı.",
            "normal": "Araçlar güvenli takip mesafesini korumalı ve ani yakınlaşma oluşturmamalıdır.",
            "abnormal": "Takip edilen araçlar arasındaki mesafe zaman içinde hızlı azaldığı için sistem olayı insan incelemesi adayı olarak işaretledi.",
            "location": "Kanıt karesinde işaretlenen kutu ve takip iziyle gösterilen araçların bulunduğu bölge.",
        }
    if event.event_type == "Collision / bbox overlap":
        return {
            "title": "Çarpışma / temas şüphesi",
            "vehicle": f"{class_name} #{event.track_id}{pair_text} aynı karede belirgin biçimde üst üste bindi.",
            "normal": "Araçların takip kutuları sahnede birbirinden ayrık kalmalı ve temas/örtüşme riski oluşturmamalıdır.",
            "abnormal": "İki takip kutusu aynı karede anlamlı oranda örtüştüğü için sistem bunu güçlü inceleme olayı olarak işaretledi.",
            "location": "Kanıt karesinde kırmızı kutularla işaretlenen örtüşme bölgesi.",
        }
    if event.event_type == "Relative high-speed movement":
        return {
            "title": "Göreli yüksek hız davranışı",
            "vehicle": f"{class_name} #{event.track_id} sahnedeki diğer araçlara göre daha hızlı hareket etti.",
            "normal": "Araç hızı sahnedeki trafik akışına yakın olmalı ve çevredeki araçlardan belirgin şekilde kopmamalıdır.",
            "abnormal": "Bu resmi hız cezası değildir; kamera görüntüsünde araç hareketi sahne ortalamasından ayrıldığı için riskli davranış adayıdır.",
            "location": "Sayım çizgisi ve takip izine yakın hareket bölgesi.",
        }
    if event.event_type == "Sudden stop":
        return {
            "title": "Ani duruş davranışı",
            "vehicle": f"{class_name} #{event.track_id} hareket ettikten sonra belirgin biçimde durdu.",
            "normal": "Araç kontrollü yavaşlamalı ve arkadaki araçlar için ani risk oluşturmamalıdır.",
            "abnormal": "Araç takip geçmişinde önce hareket edip sonra durma desenine girdiği için sistem bunu inceleme adayı kabul etti.",
            "location": "Aracın son takip kutusunun bulunduğu yol bölgesi.",
        }
    if event.event_type == "Wrong-way movement":
        return {
            "title": "Ters yön davranışı",
            "vehicle": f"{class_name} #{event.track_id} beklenen trafik yönünün tersine hareket etti.",
            "normal": "Araç şerit yönüyle uyumlu ilerlemelidir.",
            "abnormal": "Takip yönü ayarlanan beklenen yol yönünden farklı olduğu için sistem bunu inceleme adayı olarak işaretledi.",
            "location": "Beklenen yönle çelişen takip izi.",
        }
    return {
        "title": _display_event_type(event.event_type),
        "vehicle": f"{class_name} #{event.track_id}: {_display_event_description(event)}",
        "normal": "Araç trafik akışından belirgin biçimde sapmamalıdır.",
        "abnormal": "Sistem bu olayı zamansal hareket analiziyle inceleme gerektiren davranış olarak kaydetti.",
        "location": "Olay kanıt karesinde işaretlenen bölge.",
    }


def _paired_track_text(event: TrafficEvent) -> str:
    import re

    ids = [value for value in re.findall(r"ID\s+(\d+)", event.description) if value != str(event.track_id)]
    if not ids:
        return ""
    return " ve " + ", ".join(f"#{value}" for value in ids)


def save_json_report(
    path: Path,
    video_name: str,
    source_video: str,
    duration_seconds: float,
    fps: float,
    total_frames: int,
    processed_frames: int,
    counts: Dict[str, int],
    congestion_level: str,
    average_processing_fps: float,
    events: Iterable[TrafficEvent],
    snapshots: Iterable[TrafficSnapshot],
    output_video: str,
    html_report: str,
    pdf_report: str,
    preview_image: str,
) -> None:
    events = list(events)
    classification, classification_label, classification_reason = classify_traffic_behavior(congestion_level, events)
    event_counts = Counter(event.event_type for event in events)
    decision_event_counts = Counter(event.event_type for event in _classification_events(events))
    payload = {
        "video_name": video_name,
        "source_video": source_video,
        "dataset": {
            "name": "Yerel kayıtlı trafik video veri seti",
            "file": source_video,
            "description": "Sistem, proje klasöründe saklanan kayıtlı trafik videolarını analiz eder.",
        },
        "duration_seconds": round(duration_seconds, 2),
        "fps": round(fps, 2),
        "total_frames": total_frames,
        "processed_frames": processed_frames,
        "counts": counts,
        "total_count": sum(counts.values()),
        "congestion_level": congestion_level,
        "behavior_classification": classification,
        "behavior_label": classification_label,
        "classification_reason": classification_reason,
        "event_based_analysis": {
            "scope": "Küçük veri seti alt kümesi prototipi",
            "decision": classification,
            "reason": classification_reason,
            "decision_event_counts": {
                _display_event_type(event_type): count
                for event_type, count in sorted(decision_event_counts.items())
            },
            "candidate_event_counts": {
                _display_event_type(event_type): count
                for event_type, count in sorted((event_counts - decision_event_counts).items())
            },
            "event_counts": {
                _display_event_type(event_type): count
                for event_type, count in sorted(event_counts.items())
            },
        },
        "problem_statement": "Kayıtlı yol videolarında trafik davranışını analiz etmek ve potansiyel anormal hareket desenlerini işaretlemek.",
        "use_cases": [
            "Trafik yoğunluğu analizi",
            "Potansiyel ters yön davranışı analizi",
            "Potansiyel ani duruş davranışı analizi",
            "Potansiyel göreli yüksek hız davranışı analizi",
        ],
        "average_processing_fps": round(average_processing_fps, 2),
        "events": [asdict(event) for event in events],
        "snapshots": [asdict(snapshot) for snapshot in snapshots],
        "output_video": output_video,
        "html_report": html_report,
        "pdf_report": pdf_report,
        "preview_image": preview_image,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def save_csv_report(path: Path, counts: Dict[str, int], events: Iterable[TrafficEvent]) -> None:
    events = list(events)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["bölüm", "ad", "değer", "zaman_saniye", "takip_id", "risk", "skor", "güven", "kanıt_görüntüsü"])
        for class_name, count in counts.items():
            writer.writerow(["sayım", _display_class_name(class_name), count, "", "", "", "", "", ""])
        for event in events:
            writer.writerow(
                [
                    "olay",
                    _display_event_type(event.event_type),
                    _display_event_description(event),
                    round(event.time_seconds, 2),
                    event.track_id,
                    getattr(event, "risk_level", ""),
                    getattr(event, "risk_score", ""),
                    getattr(event, "confidence_score", ""),
                    event.evidence_image,
                ]
            )


def save_pdf_report(
    path: Path,
    video_name: str,
    source_video: str,
    duration_seconds: float,
    processed_frames: int,
    counts: Dict[str, int],
    congestion_level: str,
    events: Iterable[TrafficEvent],
    output_video: str,
    html_report: str,
    json_report: str,
    csv_report: str,
) -> None:
    events = list(events)
    classification, classification_label, classification_reason = classify_traffic_behavior(congestion_level, events)
    total_count = sum(counts.values())
    lines = [
        "TrafficVision AI - Analiz Raporu",
        "",
        f"Video: {video_name}",
        f"Kaynak: {source_video}",
        f"Sınıflandırma: {classification}",
        f"Etiket: {classification_label}",
        f"Neden: {classification_reason}",
        f"Süre saniye: {duration_seconds:.2f}",
        f"İşlenen kare: {processed_frames}",
        f"Toplam araç/nesne: {total_count}",
        f"Yoğunluk: {_display_congestion_level(congestion_level)}",
        f"Davranış olayı: {len(events)}",
        "",
        "Sınıfa göre sayım:",
    ]
    if counts:
        lines.extend(f"- {_display_class_name(class_name)}: {count}" for class_name, count in sorted(counts.items()))
    else:
        lines.append("- Sayılan nesne yok")

    lines.extend(["", "Tespit edilen olaylar:"])
    if events:
        for event in events:
            lines.append(
                f"- {event.time_seconds:.2f} sn | {_display_event_type(event.event_type)} | "
                f"Takip #{event.track_id} | {_display_event_description(event)}"
            )
            if event.evidence_image:
                lines.append(f"  Kanıt: {event.evidence_image}")
    else:
        lines.append("- Riskli davranış olayı tespit edilmedi")

    lines.extend(
        [
            "",
            "Oluşturulan çıktılar:",
            f"- Analiz videosu: {output_video}",
            f"- HTML gösterge paneli: {html_report}",
            f"- JSON raporu: {json_report}",
            f"- CSV raporu: {csv_report}",
            "",
            "Akademik not:",
            "Sistem resmi trafik cezası üretmez. İnsan incelemesi için potansiyel anormal veya riskli trafik davranışlarını işaretler.",
        ]
    )

    _write_simple_pdf(path, lines)


def _write_simple_pdf(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wrapped_lines: list[str] = []
    for line in lines:
        wrapped_lines.extend(_wrap_pdf_line(line, width=92))

    page_height = 792
    top = 746
    line_height = 14
    lines_per_page = 48
    pages = [
        wrapped_lines[index : index + lines_per_page]
        for index in range(0, len(wrapped_lines), lines_per_page)
    ] or [[]]

    objects: list[str] = []
    catalog_id = 1
    pages_id = 2
    font_id = 3
    page_ids: list[int] = []
    content_ids: list[int] = []
    next_id = 4

    for page_lines in pages:
        page_id = next_id
        content_id = next_id + 1
        next_id += 2
        page_ids.append(page_id)
        content_ids.append(content_id)
        content = ["BT", "/F1 10 Tf", "50 746 Td"]
        for idx, line in enumerate(page_lines):
            if idx:
                content.append(f"0 -{line_height} Td")
            content.append(f"({_pdf_escape(line)}) Tj")
        content.append("ET")
        stream = "\n".join(content)
        objects.append(
            f"{content_id} 0 obj\n<< /Length {len(stream.encode('latin-1'))} >>\nstream\n{stream}\nendstream\nendobj\n"
        )
        objects.append(
            f"{page_id} 0 obj\n"
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 612 {page_height}] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_id} 0 R >>\n"
            "endobj\n"
        )

    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    fixed_objects = [
        f"{catalog_id} 0 obj\n<< /Type /Catalog /Pages {pages_id} 0 R >>\nendobj\n",
        f"{pages_id} 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>\nendobj\n",
        f"{font_id} 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    all_objects = fixed_objects + objects

    output = ["%PDF-1.4\n"]
    offsets = [0]
    for object_text in all_objects:
        offsets.append(sum(len(part.encode("latin-1")) for part in output))
        output.append(object_text)
    xref_offset = sum(len(part.encode("latin-1")) for part in output)
    output.append(f"xref\n0 {len(all_objects) + 1}\n")
    output.append("0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.append(f"{offset:010d} 00000 n \n")
    output.append(
        "trailer\n"
        f"<< /Size {len(all_objects) + 1} /Root {catalog_id} 0 R >>\n"
        "startxref\n"
        f"{xref_offset}\n"
        "%%EOF\n"
    )
    path.write_bytes("".join(output).encode("latin-1"))


def _wrap_pdf_line(line: str, width: int) -> list[str]:
    sanitized = line.encode("latin-1", errors="replace").decode("latin-1")
    if len(sanitized) <= width:
        return [sanitized]
    words = sanitized.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) > width and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines or [""]


def _pdf_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def save_html_report(
    path: Path,
    video_name: str,
    source_video: str,
    duration_seconds: float,
    fps: float,
    total_frames: int,
    processed_frames: int,
    counts: Dict[str, int],
    congestion_level: str,
    average_processing_fps: float,
    events: Iterable[TrafficEvent],
    snapshots: Iterable[TrafficSnapshot],
    output_video: str,
    json_report: str,
    csv_report: str,
    preview_image: str,
) -> None:
    events = list(events)
    snapshots = list(snapshots)
    classification, classification_label, classification_reason = classify_traffic_behavior(congestion_level, events)
    total_count = sum(counts.values())
    max_count = max(1, max(counts.values(), default=0))
    max_active = max(1, max((snapshot.active_tracks for snapshot in snapshots), default=0))
    processed_seconds = processed_frames / max(fps, 1.0)
    coverage_percent = (processed_frames / max(total_frames, 1)) * 100
    average_active = (
        sum(snapshot.active_tracks for snapshot in snapshots) / len(snapshots)
        if snapshots
        else 0.0
    )
    peak_active = max((snapshot.active_tracks for snapshot in snapshots), default=0)
    average_motion = (
        sum(snapshot.average_speed_px_per_frame for snapshot in snapshots) / len(snapshots)
        if snapshots
        else 0.0
    )
    event_rate = len(events) / max(processed_seconds, 1.0)
    event_counts = Counter(event.event_type for event in events)
    event_type_summary = (
        ", ".join(_display_event_type(event_type) for event_type in sorted(event_counts))
        if event_counts
        else "Tespit yok"
    )
    wrong_way_count = event_counts.get("Wrong-way movement", 0)
    sudden_stop_count = event_counts.get("Sudden stop", 0)
    high_speed_count = event_counts.get("Relative high-speed movement", 0)
    risky_approach_count = event_counts.get("Near collision / risky approach", 0)
    congestion_display = _display_congestion_level(congestion_level)
    status_class = "moderate"
    level_lower = congestion_level.lower()
    if "heavy" in level_lower:
        status_class = "heavy"
    elif "light" in level_lower:
        status_class = "light"
    status_label = {
        "light": "HAFİF",
        "moderate": "ORTA",
        "heavy": "YOĞUN",
    }[status_class]
    source_video_path = Path(source_video)
    source_video_size_mb = (
        source_video_path.stat().st_size / (1024 * 1024)
        if source_video_path.exists()
        else 0.0
    )

    def html_path(file_path: str) -> str:
        relative = os.path.relpath(file_path, start=path.parent)
        return escape(relative.replace(os.sep, "/"))

    def file_uri(file_path: str) -> str:
        return escape(Path(file_path).resolve().as_uri())

    preview_src = html_path(preview_image) if Path(preview_image).exists() else ""
    video_src = html_path(output_video) if Path(output_video).exists() else ""
    preview_panel = (
        f"""
        <figure class="preview">
          <video controls preload="metadata" poster="{preview_src}">
            <source src="{video_src}" type="video/mp4">
          </video>
          <figcaption>Analiz videosu: kutular, takip ID'leri, sayım çizgisi ve olay uyarıları görüntü üzerinde gösterilir</figcaption>
        </figure>
        """
        if video_src
        else (
            f"""
        <figure class="preview">
          <img src="{preview_src}" alt="İşlenmiş trafik karesi önizlemesi">
          <figcaption>İşlenen videodan açıklamalı kare önizlemesi</figcaption>
        </figure>
        """
            if preview_src
            else """
        <div class="preview placeholder">
          <strong>Önizleme mevcut değil</strong>
          <span>Görsel kare önizlemesi oluşturmak için analizi tekrar çalıştırın.</span>
        </div>
        """
        )
    )
    video_action = (
        f'<a class="action primary" href="{html_path(output_video)}">Analiz videosunu aç</a>'
        if video_src
        else """
        <span class="action">Analiz videosu yok</span>
        """
    )

    count_rows = "\n".join(
        f"""
        <tr>
          <td><span class="class-pill">{escape(_display_class_name(class_name))}</span></td>
          <td>{count}</td>
          <td><div class="bar"><span style="width: {max(8, int((count / max_count) * 100))}%"></span></div></td>
        </tr>
        """
        for class_name, count in sorted(counts.items())
    ) or '<tr><td colspan="3">Bu videoda sayım çizgisini geçen nesne yok.</td></tr>'

    event_rows = "\n".join(
        f"""
        <tr>
          <td>{escape(_display_event_type(event.event_type))}</td>
          <td>#{event.track_id}</td>
          <td>{event.time_seconds:.2f}s</td>
          <td>{escape(_display_event_description(event))}</td>
          <td>{_event_evidence_link(event, html_path)}</td>
        </tr>
        """
        for event in events
    ) or '<tr><td colspan="5">Bu analizde potansiyel anormal davranış olayı kaydedilmedi.</td></tr>'

    event_breakdown_cards = "\n".join(
        f"""
        <div class="mini-card">
          <span>{escape(_display_event_type(event_type))}</span>
          <strong>{count}</strong>
        </div>
        """
        for event_type, count in sorted(event_counts.items())
    ) or '<div class="mini-card"><span>Potansiyel davranış olayı yok</span><strong>0</strong></div>'

    prototype_cards = f"""
        <div class="mini-card">
          <span>Sayım çizgisi</span>
          <strong>{total_count}</strong>
          <small>takip edilen geçiş</small>
        </div>
        <div class="mini-card">
          <span>Yoğunluk analizi</span>
          <strong>{escape(congestion_display)}</strong>
          <small>güncel yol durumu</small>
        </div>
        <div class="mini-card">
          <span>Potansiyel ters yön</span>
          <strong>{wrong_way_count}</strong>
          <small>tespit edilen takip</small>
        </div>
        <div class="mini-card">
          <span>Potansiyel ani duruş</span>
          <strong>{sudden_stop_count}</strong>
          <small>tespit edilen takip</small>
        </div>
        <div class="mini-card">
          <span>Göreli yüksek hız</span>
          <strong>{high_speed_count}</strong>
          <small>sahne ortalamasından sapma</small>
        </div>
        <div class="mini-card">
          <span>Riskli yaklaşma</span>
          <strong>{risky_approach_count}</strong>
          <small>zamana bağlı yakın mesafe</small>
        </div>
    """

    evidence_cards = "\n".join(
        _event_evidence_card(event, html_path)
        for event in events
        if event.evidence_image and Path(event.evidence_image).exists()
    ) or """
        <div class="empty-state">
          <strong>Potansiyel anormal davranış yok</strong>
          <span>Bu videoda ters yön, ani duruş veya göreli yüksek hız için güvenilir davranış olayı üretilmedi.</span>
        </div>
    """

    event_detail_cards = _event_detail_cards(events, html_path)

    snapshot_rows = "\n".join(
        f"""
        <tr>
          <td>{snapshot.time_seconds:.2f}s</td>
          <td>{snapshot.active_tracks}</td>
          <td>{escape(_display_congestion_level(snapshot.congestion_level))}</td>
          <td>{snapshot.average_speed_px_per_frame:.2f}</td>
          <td><div class="bar compact"><span style="width: {max(6, int((snapshot.active_tracks / max_active) * 100))}%"></span></div></td>
        </tr>
        """
        for snapshot in snapshots[-30:]
    ) or '<tr><td colspan="5">Zaman çizelgesi örneği mevcut değil.</td></tr>'

    timeline_bars = "\n".join(
        f"""
        <span
          style="height: {max(10, int((snapshot.active_tracks / max_active) * 92))}px"
          title="{snapshot.time_seconds:.2f}s: {snapshot.active_tracks} aktif nesne"
        ></span>
        """
        for snapshot in snapshots[-36:]
    ) or "<em>Zaman çizelgesi verisi yok</em>"

    count_cards = "\n".join(
        f"""
        <div class="mini-card">
          <span>{escape(_display_class_name(class_name))}</span>
          <strong>{count}</strong>
        </div>
        """
        for class_name, count in sorted(counts.items())
    ) or '<div class="mini-card"><span>Geçiş yok</span><strong>0</strong></div>'

    html = f"""<!doctype html>
<html lang="tr" dir="ltr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>TrafficVision AI Davranış Analizi - {escape(video_name)}</title>
  <style>
    :root {{
      --bg: #eef1ed;
      --surface: #ffffff;
      --surface-2: #f8faf7;
      --ink: #17211d;
      --muted: #65716c;
      --line: #d8dfd8;
      --accent: #087b72;
      --accent-strong: #045f59;
      --coral: #c95338;
      --amber: #c9931e;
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
    .topbar {{
      background: var(--ink);
      color: #ffffff;
      border-bottom: 4px solid var(--accent);
    }}
    .topbar-inner {{
      width: min(1240px, calc(100% - 40px));
      margin: 0 auto;
      padding: 18px 0;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 18px;
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
    }}
    .brand-mark {{
      width: 42px;
      height: 42px;
      border-radius: 8px;
      background: linear-gradient(135deg, var(--accent), var(--coral));
      display: grid;
      place-items: center;
      font-weight: 800;
    }}
    .brand h1 {{
      margin: 0;
      font-size: 22px;
      line-height: 1.2;
    }}
    .brand p {{
      margin: 2px 0 0;
      color: #cbd8d2;
      font-size: 13px;
    }}
    .run-meta {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      justify-content: flex-end;
    }}
    .chip {{
      border: 1px solid rgba(255, 255, 255, 0.20);
      border-radius: 999px;
      padding: 7px 10px;
      color: #dbe6e1;
      font-size: 13px;
      white-space: nowrap;
    }}
    main {{
      width: min(1240px, calc(100% - 40px));
      margin: 0 auto;
      padding: 24px 0 42px;
    }}
    .hero {{
      display: grid;
      grid-template-columns: minmax(0, 1.02fr) minmax(420px, 0.98fr);
      gap: 20px;
      align-items: stretch;
      margin-bottom: 20px;
    }}
    .hero-panel, .preview, .metric, .panel, .mini-card, .pipeline-step {{
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
    }}
    .hero-panel {{
      padding: 28px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      min-height: 360px;
    }}
    .eyebrow {{
      color: var(--accent-strong);
      font-size: 13px;
      font-weight: 800;
      text-transform: uppercase;
      margin: 0 0 10px;
    }}
    .hero h2 {{
      font-size: 42px;
      line-height: 1.08;
      margin: 0;
    }}
    .hero-copy {{
      color: var(--muted);
      max-width: 680px;
      margin: 16px 0 0;
      font-size: 16px;
    }}
    .hero-actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 24px;
    }}
    .action {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 40px;
      padding: 9px 13px;
      border-radius: 7px;
      border: 1px solid var(--line);
      color: var(--ink);
      background: var(--surface-2);
      font-size: 14px;
      font-weight: 650;
    }}
    .action.primary {{
      background: var(--accent);
      border-color: var(--accent);
      color: #ffffff;
    }}
    .preview {{
      margin: 0;
      padding: 10px;
      display: flex;
      flex-direction: column;
      min-height: 360px;
    }}
    .preview img, .preview video {{
      width: 100%;
      height: 100%;
      min-height: 298px;
      object-fit: contain;
      border-radius: 6px;
      border: 1px solid var(--line);
      background: #111a16;
    }}
    .preview figcaption, .preview span {{
      color: var(--muted);
      font-size: 13px;
      margin-top: 9px;
    }}
    .preview.placeholder {{
      align-items: center;
      justify-content: center;
      gap: 8px;
      text-align: center;
    }}
    .metrics {{
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 14px;
      margin-bottom: 20px;
    }}
    .metric {{
      padding: 18px;
      min-height: 126px;
      box-shadow: none;
    }}
    .metric span {{
      color: var(--muted);
      display: block;
      font-size: 13px;
      font-weight: 650;
    }}
    .metric strong {{
      display: block;
      font-size: 32px;
      line-height: 1.15;
      margin-top: 10px;
    }}
    .metric strong.text-value {{
      font-size: 22px;
      overflow-wrap: anywhere;
    }}
    .metric small {{
      display: block;
      color: var(--muted);
      margin-top: 7px;
    }}
    .status {{
      display: inline-flex;
      margin-top: 12px;
      padding: 5px 8px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 750;
    }}
    .status.light {{ background: #e7f5ed; color: var(--green); }}
    .status.moderate {{ background: #fff3d8; color: #8a6112; }}
    .status.heavy {{ background: #fae7e1; color: var(--coral); }}
    .layout {{
      display: grid;
      grid-template-columns: minmax(0, 1.15fr) minmax(340px, 0.85fr);
      gap: 20px;
      align-items: start;
    }}
    .panel {{
      padding: 20px;
      margin-bottom: 20px;
      box-shadow: none;
      overflow-x: auto;
    }}
    .panel-header {{
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 18px;
      margin-bottom: 16px;
    }}
    .panel h3 {{
      margin: 0;
      font-size: 20px;
      line-height: 1.25;
    }}
    .panel p {{
      margin: 5px 0 0;
      color: var(--muted);
    }}
    .mini-grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
    }}
    .mini-card {{
      box-shadow: none;
      padding: 14px;
      background: var(--surface-2);
    }}
    .mini-card span {{
      color: var(--muted);
      font-size: 13px;
      font-weight: 650;
      text-transform: capitalize;
    }}
    .mini-card strong {{
      display: block;
      margin-top: 8px;
      font-size: 26px;
      line-height: 1.15;
      overflow-wrap: anywhere;
    }}
    .mini-card small {{
      display: block;
      color: var(--muted);
      margin-top: 6px;
    }}
    .pipeline {{
      display: grid;
      grid-template-columns: 1fr;
      gap: 10px;
    }}
    .pipeline-step {{
      box-shadow: none;
      background: var(--surface-2);
      padding: 14px;
      min-height: 150px;
    }}
    .pipeline-step b {{
      display: inline-grid;
      place-items: center;
      width: 28px;
      height: 28px;
      border-radius: 7px;
      background: #e6f2ef;
      color: var(--accent-strong);
      font-size: 13px;
      margin-bottom: 10px;
    }}
    .pipeline-step strong {{
      display: block;
      margin-bottom: 7px;
    }}
    .pipeline-step p {{
      font-size: 13px;
      margin: 0;
    }}
    .timeline-strip {{
      height: 128px;
      display: flex;
      align-items: end;
      gap: 6px;
      padding: 16px 10px 10px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: linear-gradient(180deg, #ffffff, #f7faf8);
    }}
    .timeline-strip span {{
      flex: 1;
      min-width: 6px;
      border-radius: 5px 5px 0 0;
      background: linear-gradient(180deg, var(--accent), var(--amber));
    }}
    .explain-grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
    }}
    .explain-card {{
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 14px;
    }}
    .explain-card b {{
      display: inline-grid;
      place-items: center;
      width: 28px;
      height: 28px;
      border-radius: 7px;
      color: #ffffff;
      background: var(--accent);
      margin-bottom: 10px;
    }}
    .explain-card strong {{
      display: block;
      margin-bottom: 6px;
    }}
    .explain-card p {{
      margin: 0;
      color: var(--muted);
      font-size: 14px;
    }}
    .explain-card.wide {{
      grid-column: span 3;
    }}
    .explain-card.wide p {{
      margin-top: 8px;
    }}
    .talk-track {{
      border-left: 4px solid var(--accent);
      background: #f6fbf9;
      padding: 14px;
      border-radius: 8px;
      color: var(--muted);
      margin-top: 14px;
    }}
    .evidence-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }}
    .evidence-card {{
      background: var(--surface-2);
      border: 1px solid var(--line);
      border-radius: 8px;
      overflow: hidden;
    }}
    .evidence-card img {{
      display: block;
      width: 100%;
      aspect-ratio: 16 / 9;
      object-fit: contain;
      background: #111a16;
      border-bottom: 1px solid var(--line);
    }}
    .evidence-card div {{
      padding: 12px;
    }}
    .evidence-card span {{
      color: var(--coral);
      display: block;
      font-size: 12px;
      font-weight: 800;
      text-transform: uppercase;
      margin-bottom: 5px;
    }}
    .evidence-card strong {{
      display: block;
      margin-bottom: 6px;
    }}
    .evidence-card p {{
      margin: 0;
      color: var(--muted);
      font-size: 13px;
    }}
    .empty-state {{
      border: 1px dashed var(--line);
      border-radius: 8px;
      padding: 18px;
      background: var(--surface-2);
      color: var(--muted);
    }}
    .empty-state strong, .empty-state span {{
      display: block;
    }}
    .muted {{
      color: var(--muted);
    }}
    .table-link {{
      color: var(--accent-strong);
      font-weight: 750;
      text-decoration: underline;
      text-underline-offset: 3px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      min-width: 620px;
    }}
    th, td {{
      padding: 12px 10px;
      border-bottom: 1px solid var(--line);
      text-align: left;
      vertical-align: middle;
    }}
    th {{
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
      background: var(--surface-2);
    }}
    .bar {{
      height: 12px;
      min-width: 130px;
      overflow: hidden;
      border-radius: 999px;
      background: #e4ebe6;
    }}
    .bar span {{
      display: block;
      height: 100%;
      border-radius: inherit;
      background: linear-gradient(90deg, var(--accent), var(--coral));
    }}
    .compact {{ height: 9px; }}
    .class-pill {{
      display: inline-flex;
      padding: 5px 9px;
      border-radius: 999px;
      background: #edf5f2;
      color: var(--accent-strong);
      font-weight: 750;
      text-transform: capitalize;
    }}
    .definition-list {{
      display: grid;
      gap: 12px;
    }}
    .definition {{
      padding-bottom: 12px;
      border-bottom: 1px solid var(--line);
    }}
    .definition:last-child {{ border-bottom: 0; padding-bottom: 0; }}
    .definition strong {{ display: block; }}
    .definition span {{ color: var(--muted); display: block; margin-top: 4px; }}
    .files {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }}
    .file {{
      display: block;
      background: var(--surface-2);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 12px;
      direction: ltr;
      text-align: left;
      overflow-wrap: anywhere;
      color: var(--muted);
      font-size: 13px;
    }}
    .list {{
      margin: 0;
      padding-left: 18px;
      color: var(--muted);
    }}
    .list li {{ margin-bottom: 8px; }}
    @media (max-width: 980px) {{
      .hero, .layout {{ grid-template-columns: 1fr; }}
      .metrics {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .pipeline {{ grid-template-columns: 1fr; }}
      .hero h2 {{ font-size: 34px; }}
    }}
    @media (max-width: 640px) {{
      .topbar-inner, main {{ width: min(100% - 24px, 1240px); }}
      .topbar-inner {{ align-items: flex-start; flex-direction: column; }}
      .run-meta {{ justify-content: flex-start; }}
      .hero-panel {{ min-height: auto; padding: 22px; }}
      .hero h2 {{ font-size: 29px; }}
      .metrics, .mini-grid, .pipeline, .files, .evidence-grid, .explain-grid {{ grid-template-columns: 1fr; }}
      .explain-card.wide {{ grid-column: auto; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <div class="brand-mark">TV</div>
        <div>
          <h1>TrafficVision AI</h1>
          <p>Akıllı trafik davranışı analiz sistemi</p>
        </div>
      </div>
      <div class="run-meta">
        <span class="chip">Kaynak: {escape(video_name)}</span>
        <span class="chip">YOLOv8 + Takip + Davranış Analizi</span>
        <span class="chip">{processed_frames} kare işlendi</span>
      </div>
    </div>
  </header>

  <main>
    <section class="hero">
      <div class="hero-panel">
        <div>
          <p class="eyebrow">Akıllı Trafik Davranışı Analiz Sistemi</p>
          <h2>Kayıtlı videodan trafik davranışı ve riskli hareket deseni analizi.</h2>
          <p class="hero-copy">Sistem, YOLO ile araçları algılar; asıl analiz katmanı ise takip edilen nesnelerin zaman içindeki hareketini inceler. Çıktılar yasal ceza veya kesin karar değildir; trafik akışından farklı görünen potansiyel davranış olaylarını inceleme için işaretler.</p>
        </div>
        <div class="hero-actions">
          {video_action}
          <a class="action" href="{html_path(json_report)}" download>JSON indir</a>
          <a class="action" href="{html_path(csv_report)}" download>CSV indir</a>
        </div>
      </div>
      {preview_panel}
    </section>

    <section class="metrics" aria-label="Temel performans göstergeleri">
      <div class="metric">
        <span>Davranış sınıflandırması</span>
        <strong class="text-value">{escape(classification_label)}</strong>
        <small>{escape(classification_reason)}</small>
      </div>
      <div class="metric">
        <span>Toplam sayılan nesne</span>
        <strong>{total_count}</strong>
        <small>Sayım çizgisi geçişleri</small>
      </div>
      <div class="metric">
        <span>Trafik durumu</span>
        <strong>{escape(congestion_display)}</strong>
        <i class="status {status_class}">{status_label}</i>
      </div>
      <div class="metric">
        <span>Potansiyel davranış olayları</span>
        <strong class="text-value">{escape(event_type_summary)}</strong>
        <small>{len(events)} toplam olay, analiz edilen saniye başına {event_rate:.2f}</small>
      </div>
      <div class="metric">
        <span>İşleme hızı</span>
        <strong>{average_processing_fps:.2f}</strong>
        <small>saniyedeki kare</small>
      </div>
    </section>

    <div class="layout">
      <div>
        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>Normal / Anormal Kararı</h3>
              <p>Bu prototip, küçük dataset subset'i üzerinde tek kareden değil, araç hareketlerinin zaman içindeki değişiminden karar üretir.</p>
            </div>
          </div>
          <div class="talk-track">
            <strong>{escape(classification)}</strong><br>
            Karar nedeni: {escape(classification_reason)}. Bu sonuç hukuki ihlal kararı değildir; insan incelemesi için üretilen zamansal davranış teşhisidir.
          </div>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>Videonun Altındaki Ayrıntılı Açıklama</h3>
              <p>Bu bölüm, sistemin videoda hangi hareketleri normal akıştan sapma adayı olarak gördüğünü açıklar. Nihai Normal/Anormal kararı yalnızca güçlü olaylar karar eşiğini geçtiğinde değişir.</p>
            </div>
          </div>
          <div class="explain-grid">{event_detail_cards}</div>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>Sistem Kullanımı</h3>
              <p>Analiz sürecinin kullanıcı tarafından izlenen temel adımları.</p>
            </div>
          </div>
          <div class="explain-grid">
            <div class="explain-card">
              <b>1</b>
              <strong>Video seç</strong>
              <p>MP4, AVI, MOV veya MKV formatında kayıtlı trafik videosunu sisteme yükle.</p>
            </div>
            <div class="explain-card">
              <b>2</b>
              <strong>Ayarları belirle</strong>
              <p>Sayım çizgisi, güven eşiği, beklenen trafik yönü ve isteğe bağlı kare sınırını ayarla.</p>
            </div>
            <div class="explain-card">
              <b>3</b>
              <strong>Raporları incele</strong>
              <p>İşlenmiş video, gösterge paneli, CSV, JSON ve olay kanıt karelerini çıktı klasöründen aç.</p>
            </div>
          </div>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>Davranış Analizi Modülleri</h3>
              <p>Sistemin takip verisinden ürettiği trafik davranışı çıktıları.</p>
            </div>
          </div>
          <div class="mini-grid">{prototype_cards}</div>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>Sınıfa Göre Trafik Akışı</h3>
              <p>Takip edilen merkez noktası sanal çizgiyi geçtiğinde nesne sayılır.</p>
            </div>
          </div>
          <div class="mini-grid">{count_cards}</div>
          <table>
            <thead><tr><th>Nesne sınıfı</th><th>Sayı</th><th>Oran</th></tr></thead>
            <tbody>{count_rows}</tbody>
          </table>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>Potansiyel Davranış Olay Günlüğü</h3>
              <p>Takip sonrası işaretlenen anormal hareket desenleri ve inceleme için kare kanıtları.</p>
            </div>
          </div>
          <div class="mini-grid">{event_breakdown_cards}</div>
          <table>
            <thead><tr><th>Olay</th><th>Takip ID</th><th>Zaman</th><th>Açıklama</th><th>Kanıt</th></tr></thead>
            <tbody>{event_rows}</tbody>
          </table>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>Davranış Kanıt Galerisi</h3>
            </div>
          </div>
          <div class="evidence-grid">{evidence_cards}</div>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>Zaman Çizelgesi Yoğunluğu</h3>
              <p>Her çubuk analiz edilen bölümdeki bir anda aktif takip edilen nesneleri gösterir.</p>
            </div>
          </div>
          <div class="timeline-strip">{timeline_bars}</div>
          <table>
            <thead><tr><th>Zaman</th><th>Aktif nesne</th><th>Trafik durumu</th><th>Ort. hareket</th><th>Yoğunluk</th></tr></thead>
            <tbody>{snapshot_rows}</tbody>
          </table>
        </section>
      </div>

      <aside>
        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>Çalışma Özeti</h3>
              <p>Geçerli analiz oturumu için genel bağlam.</p>
            </div>
          </div>
          <div class="definition-list">
            <div class="definition"><strong>Video süresi</strong><span>{duration_seconds:.2f} saniye</span></div>
            <div class="definition"><strong>Analiz edilen bölüm</strong><span>{processed_seconds:.2f} saniye (kaynağın %{coverage_percent:.1f})</span></div>
            <div class="definition"><strong>Kare hızı</strong><span>{fps:.2f} FPS</span></div>
            <div class="definition"><strong>Ortalama aktif takip</strong><span>{average_active:.1f}</span></div>
            <div class="definition"><strong>En yüksek aktif takip</strong><span>{peak_active}</span></div>
            <div class="definition"><strong>Ortalama piksel hareketi</strong><span>{average_motion:.2f} px/kare</span></div>
          </div>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>Veri Seti ve Girdi Videosu</h3>
              <p>Bu analizde kullanılan kayıtlı trafik verisi.</p>
            </div>
          </div>
          <div class="definition-list">
            <div class="definition"><strong>Veri seti türü</strong><span>Yerel kayıtlı trafik videosu</span></div>
            <div class="definition"><strong>Kullanılan dosya</strong><span>{escape(source_video)}</span></div>
            <div class="definition"><strong>Dosya boyutu</strong><span>{source_video_size_mb:.2f} MB</span></div>
            <div class="definition"><strong>Toplam video süresi</strong><span>{duration_seconds:.2f} saniye</span></div>
            <div class="definition"><strong>Toplam kare</strong><span>{total_frames}</span></div>
            <div class="definition"><strong>Analiz edilen kare</strong><span>{processed_frames}</span></div>
          </div>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>İşleme Akışı</h3>
              <p>Ham görüntüden açıklanabilir trafik analitiğine.</p>
            </div>
          </div>
          <div class="pipeline">
            <div class="pipeline-step"><b>01</b><strong>Video</strong><p>Kayıtlı görüntüyü OpenCV ile yükle.</p></div>
            <div class="pipeline-step"><b>02</b><strong>YOLO Tespiti</strong><p>Her karede trafik nesnelerini tespit et.</p></div>
            <div class="pipeline-step"><b>03</b><strong>Takip ID'leri</strong><p>Nesnelere ID ata ve kareler boyunca takip et.</p></div>
            <div class="pipeline-step"><b>04</b><strong>Sayım Çizgisi</strong><p>Sanal çizgiyi geçen takip edilen nesneleri say.</p></div>
            <div class="pipeline-step"><b>05</b><strong>Yoğunluk Analizi</strong><p>Yoğunluk ve hareketten yol durumunu tahmin et.</p></div>
            <div class="pipeline-step"><b>06</b><strong>Davranış Analizi</strong><p>Ters yön, ani duruş, göreli yüksek hız ve akıştan sapma gibi potansiyel riskli hareket desenlerini işaretle.</p></div>
            <div class="pipeline-step"><b>07</b><strong>Gösterge Paneli Raporu</strong><p>Video, gösterge paneli, JSON ve CSV çıktısı üret.</p></div>
          </div>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>Metrik Açıklamaları</h3>
              <p>Gösterge panelindeki sayıların sistem içindeki anlamları.</p>
            </div>
          </div>
          <div class="definition-list">
            <div class="definition"><strong>Toplam sayılan nesne</strong><span>Ayarlanan sayım çizgisini geçen takipler.</span></div>
            <div class="definition"><strong>Trafik durumu</strong><span>Aktif nesne sayısı ve piksel hareketine dayalı kural tabanlı tahmin.</span></div>
            <div class="definition"><strong>Potansiyel davranış olayları</strong><span>Takip edilen hareketin normal akıştan veya sahne içi hız referansından belirgin biçimde ayrıldığı durumlar.</span></div>
            <div class="definition"><strong>Piksel hareketi</strong><span>Kareden kareye göreli hareket; kalibre edilmiş gerçek hız değildir.</span></div>
          </div>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>Sınırlamalar ve Sonraki Adımlar</h3>
              <p>Sistemin mevcut kapsamı ve geliştirilebilecek alanlar.</p>
            </div>
          </div>
          <ul class="list">
            <li>Doğruluk kamera açısına, görünürlüğe ve sayım çizgisi konumuna bağlıdır.</li>
            <li>Takip, kalabalık sahnelerde veya yoğun örtüşmede kimliği kaybedebilir.</li>
            <li>Gelecek sürümlerde şerit bazlı sayım, gerçek hız kalibrasyonu, canlı kamera girişi ve daha güçlü takip algoritmaları eklenebilir.</li>
          </ul>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h3>Oluşturulan Dosyalar</h3>
              <p>Bu analiz çalışması tarafından oluşturulan çıktılar.</p>
            </div>
          </div>
          <div class="files">
            <a class="file" href="{file_uri(output_video)}">{escape(output_video)}</a>
            <a class="file" href="{file_uri(json_report)}" download>{escape(json_report)}</a>
            <a class="file" href="{file_uri(csv_report)}" download>{escape(csv_report)}</a>
            <a class="file" href="{file_uri(preview_image)}">{escape(preview_image)}</a>
          </div>
        </section>
      </aside>
    </div>
  </main>
</body>
</html>
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
