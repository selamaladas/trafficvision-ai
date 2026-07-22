import re
from typing import Dict, Tuple

import cv2
import numpy as np

from traffic_ai.types import Point, Track, TrafficEvent


COLORS: Dict[str, Tuple[int, int, int]] = {
    "car": (60, 180, 75),
    "bus": (60, 180, 75),
    "truck": (60, 180, 75),
    "motorcycle": (60, 180, 75),
    "bicycle": (60, 180, 75),
    "person": (60, 180, 75),
}

PRIMARY_EVENT_COLOR = (0, 0, 255)
SECONDARY_EVENT_COLOR = (0, 96, 255)

EVENT_LABELS = {
    "Wrong-way movement": "Potansiyel ters yon",
    "Sudden stop": "Potansiyel ani durus",
    "Relative high-speed movement": "Potansiyel goreli yuksek hiz",
    "Near collision / risky approach": "Potansiyel riskli yaklasma",
    "Collision / bbox overlap": "Potansiyel carpisma / temas",
}

CONGESTION_LABELS = {
    "Unknown": "Bilinmiyor",
    "Light traffic": "Hafif trafik",
    "Moderate congestion": "Orta yogunluk",
    "Heavy congestion": "Yogun trafik",
}

CLASS_LABELS = {
    "car": "Araba",
    "bus": "Otobus",
    "truck": "Kamyon",
    "motorcycle": "Motosiklet",
    "bicycle": "Bisiklet",
    "person": "Yaya",
}


def _label(value: str, labels: Dict[str, str]) -> str:
    return labels.get(value, value)


def draw_frame(
    frame: np.ndarray,
    tracks: list[Track],
    count_line: tuple[Point, Point],
    counts: Dict[str, int],
    congestion_level: str,
    recent_events: list[TrafficEvent],
) -> np.ndarray:
    output = frame.copy()
    height, width = output.shape[:2]
    visible_track_ids = {track.track_id for track in tracks}
    active_event = _active_visible_event(recent_events, visible_track_ids)
    active_event_ids = _event_track_ids(active_event) if active_event else set()
    recent_event_ids = set().union(*(_event_track_ids(event) for event in recent_events)) if recent_events else set()
    cv2.line(
        output,
        (int(count_line[0][0]), int(count_line[0][1])),
        (int(count_line[1][0]), int(count_line[1][1])),
        (30, 30, 230),
        2,
        cv2.LINE_AA,
    )

    for track in tracks:
        x1, y1, x2, y2 = [int(value) for value in track.bbox]
        is_risky = track.track_id in active_event_ids or track.track_id in recent_event_ids
        is_primary_risk = active_event is not None and track.track_id == active_event.track_id
        is_related_risk = active_event is not None and track.track_id in active_event_ids and not is_primary_risk
        color = PRIMARY_EVENT_COLOR if is_primary_risk else SECONDARY_EVENT_COLOR if is_related_risk else COLORS.get(track.class_name, (60, 180, 75))
        thickness = 5 if is_risky else 2
        box_area = max(0, x2 - x1) * max(0, y2 - y1)
        if len(track.positions) >= 3 and box_area > 900:
            points = np.array(track.positions[-8:], dtype=np.int32).reshape((-1, 1, 2))
            cv2.polylines(output, [points], False, color, thickness, cv2.LINE_AA)
        cv2.rectangle(output, (x1, y1), (x2, y2), color, thickness, cv2.LINE_AA)
        center = tuple(int(value) for value in track.center)
        cv2.circle(output, center, 3, color, -1, cv2.LINE_AA)
        if box_area > 650:
            if is_primary_risk:
                label = f"Riskli Arac #{track.track_id}"
            elif is_related_risk:
                label = f"Ilgili Arac #{track.track_id}"
            else:
                label = f"#{track.track_id}"
            (label_w, label_h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
            tag_y1 = max(0, y1 - label_h - 9)
            tag_y2 = max(label_h + 8, y1)
            cv2.rectangle(output, (x1, tag_y1), (min(width - 1, x1 + label_w + 8), tag_y2), color, -1)
            cv2.putText(
                output,
                label,
                (x1 + 4, tag_y2 - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )
        if is_risky and box_area > 650:
            _draw_risk_focus(output, track, active_event if is_primary_risk else None)

    current_event = _label(active_event.event_type, EVENT_LABELS) if active_event else "Monitoring"
    risk = _event_risk(active_event) if active_event else "LOW"
    evidence = "Generated" if active_event and active_event.evidence_image else ("Pending" if active_event else "Waiting")
    overlay_text = [
        f"Tespit Edilen Arac: {len(tracks)}",
        f"Takip Edilen Arac: {len(tracks)}",
        f"Guncel Olay: {current_event}",
        f"Risk: {risk}",
        f"Kanıt: {_evidence_label(evidence)}",
    ]

    panel_w = min(330, max(250, int(width * 0.34)))
    panel_h = 16 + len(overlay_text) * 18
    panel = output.copy()
    cv2.rectangle(panel, (8, 8), (panel_w, panel_h), (20, 29, 25), -1)
    output = cv2.addWeighted(panel, 0.58, output, 0.42, 0)
    y = 26
    for text in overlay_text:
        color = (255, 255, 255)
        if text.startswith("Guncel Olay:") and active_event:
            color = (190, 230, 255)
        if text.startswith("Risk:") and active_event:
            color = (170, 205, 255)
        cv2.putText(output, text, (16, y), cv2.FONT_HERSHEY_SIMPLEX, 0.43, color, 1, cv2.LINE_AA)
        y += 18

    if active_event:
        banner = (
            f"RISK TESPIT EDILDI | Arac #{active_event.track_id} | "
            f"Skor {_risk_score(active_event)}/100 | {_event_reason(active_event)}"
        )
        banner_h = 34
        banner_y1 = max(8, height - banner_h - 12)
        banner_panel = output.copy()
        cv2.rectangle(banner_panel, (8, banner_y1), (width - 8, banner_y1 + banner_h), PRIMARY_EVENT_COLOR, -1)
        output = cv2.addWeighted(banner_panel, 0.72, output, 0.28, 0)
        cv2.putText(output, banner, (18, banner_y1 + 23), cv2.FONT_HERSHEY_SIMPLEX, _fit_scale(banner, width - 36, 0.55, 2), (255, 255, 255), 2, cv2.LINE_AA)

    return output


def draw_evidence_frame(frame: np.ndarray, tracks: list[Track], event: TrafficEvent) -> np.ndarray:
    """Tek bir davranış olayı için odaklanmış kanıt görüntüsü oluşturur."""
    selected_ids = _event_track_ids(event)
    selected_tracks = [track for track in tracks if track.track_id in selected_ids]
    if not selected_tracks:
        evidence = frame.copy()
        _draw_evidence_header(evidence, event)
        return evidence

    height, width = frame.shape[:2]
    x1 = min(int(track.bbox[0]) for track in selected_tracks)
    y1 = min(int(track.bbox[1]) for track in selected_tracks)
    x2 = max(int(track.bbox[2]) for track in selected_tracks)
    y2 = max(int(track.bbox[3]) for track in selected_tracks)

    box_w = max(1, x2 - x1)
    box_h = max(1, y2 - y1)
    padding = max(70, int(max(box_w, box_h) * 1.7))
    crop_x1 = max(0, x1 - padding)
    crop_y1 = max(0, y1 - padding)
    crop_x2 = min(width, x2 + padding)
    crop_y2 = min(height, y2 + padding)

    crop = frame[crop_y1:crop_y2, crop_x1:crop_x2].copy()
    crop_h, crop_w = crop.shape[:2]
    scale = min(3.0, max(1.0, 920.0 / max(crop_w, 1)))
    if crop_w < 720:
        crop = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    scale_x = crop.shape[1] / max(crop_w, 1)
    scale_y = crop.shape[0] / max(crop_h, 1)
    for track in selected_tracks:
        color = SECONDARY_EVENT_COLOR if track.track_id != event.track_id else PRIMARY_EVENT_COLOR
        tx1 = int((track.bbox[0] - crop_x1) * scale_x)
        ty1 = int((track.bbox[1] - crop_y1) * scale_y)
        tx2 = int((track.bbox[2] - crop_x1) * scale_x)
        ty2 = int((track.bbox[3] - crop_y1) * scale_y)
        cv2.rectangle(crop, (tx1, ty1), (tx2, ty2), color, 3, cv2.LINE_AA)
        label = f"#{track.track_id}"
        (label_w, label_h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.62, 2)
        tag_y1 = max(0, ty1 - label_h - 12)
        tag_y2 = max(label_h + 10, ty1)
        cv2.rectangle(crop, (tx1, tag_y1), (min(crop.shape[1] - 1, tx1 + label_w + 12), tag_y2), color, -1)
        cv2.putText(
            crop,
                label,
                (tx1 + 6, tag_y2 - 7),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                (255, 255, 255),
                2,
            cv2.LINE_AA,
        )
        if len(track.positions) >= 3:
            points = [
                (
                    int((point[0] - crop_x1) * scale_x),
                    int((point[1] - crop_y1) * scale_y),
                )
                for point in track.positions[-12:]
            ]
            cv2.polylines(crop, [np.array(points, dtype=np.int32).reshape((-1, 1, 2))], False, color, 2, cv2.LINE_AA)

    _draw_evidence_header(crop, event)
    return crop


def _event_track_ids(event: TrafficEvent) -> set[int]:
    ids = {event.track_id}
    if event.event_type in {"Near collision / risky approach", "Collision / bbox overlap"}:
        ids.update(int(value) for value in re.findall(r"ID\s+(\d+)", event.description))
    return ids


def _active_visible_event(recent_events: list[TrafficEvent], visible_track_ids: set[int]) -> TrafficEvent | None:
    for event in reversed(recent_events):
        if _event_track_ids(event) & visible_track_ids:
            return event
    return recent_events[-1] if recent_events else None


def _draw_risk_focus(image: np.ndarray, track: Track, event: TrafficEvent | None) -> None:
    height, width = image.shape[:2]
    x1, y1, x2, y2 = [int(value) for value in track.bbox]
    cx, cy = (int(value) for value in track.center)
    radius = max(18, int(max(x2 - x1, y2 - y1) * 0.70))
    pulse = int((track.last_seen_frame % 12) * 1.8)
    cv2.circle(image, (cx, cy), radius + pulse, PRIMARY_EVENT_COLOR, 3, cv2.LINE_AA)
    cv2.circle(image, (cx, cy), max(6, radius // 5), PRIMARY_EVENT_COLOR, -1, cv2.LINE_AA)

    arrow_top = max(16, y1 - 72)
    arrow_mid = max(12, y1 - 18)
    cv2.arrowedLine(
        image,
        (cx, arrow_top),
        (cx, arrow_mid),
        PRIMARY_EVENT_COLOR,
        4,
        cv2.LINE_AA,
        tipLength=0.30,
    )

    title = f"RISKLI ARAC #{track.track_id}"
    reason = _event_reason(event) if event else "Zamansal risk tespit edildi"
    score = _risk_score(event) if event else 85
    popup_lines = [title, f"Skor: {score}/100", reason]
    popup_w = min(270, max(170, x2 - x1 + 80))
    popup_h = 68
    popup_x1 = min(max(8, cx - popup_w // 2), max(8, width - popup_w - 8))
    popup_y1 = max(8, y1 - popup_h - 78)
    popup_y2 = popup_y1 + popup_h
    panel = image.copy()
    cv2.rectangle(panel, (popup_x1, popup_y1), (popup_x1 + popup_w, popup_y2), (30, 34, 32), -1)
    cv2.rectangle(panel, (popup_x1, popup_y1), (popup_x1 + popup_w, popup_y2), PRIMARY_EVENT_COLOR, 2)
    cv2.addWeighted(panel, 0.84, image, 0.16, 0, dst=image)
    cv2.putText(image, popup_lines[0], (popup_x1 + 10, popup_y1 + 21), cv2.FONT_HERSHEY_SIMPLEX, _fit_scale(popup_lines[0], popup_w - 20, 0.48, 1), (255, 255, 255), 1, cv2.LINE_AA)
    cv2.putText(image, popup_lines[1], (popup_x1 + 10, popup_y1 + 43), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (220, 235, 255), 1, cv2.LINE_AA)
    cv2.putText(image, popup_lines[2], (popup_x1 + 10, popup_y1 + 61), cv2.FONT_HERSHEY_SIMPLEX, _fit_scale(popup_lines[2], popup_w - 20, 0.38, 1), (220, 235, 255), 1, cv2.LINE_AA)


def _event_reason(event: TrafficEvent | None) -> str:
    if event is None:
        return "Zamansal risk tespit edildi"
    if event.event_type == "Relative high-speed movement":
        return "Goreli hiz esigi asti"
    if event.event_type == "Near collision / risky approach":
        return "Mesafe hizla azaldi"
    if event.event_type == "Collision / bbox overlap":
        return "Kutular ust uste bindi"
    if event.event_type == "Wrong-way movement":
        return "Hareket yonu guvensiz"
    if event.event_type == "Sudden stop":
        return "Ani durus deseni tespit edildi"
    return "Trafik davranis riski tespit edildi"


def _risk_score(event: TrafficEvent | None) -> int:
    if event is None:
        return 78
    if getattr(event, "risk_score", 0):
        return int(event.risk_score)
    event_type = event.event_type
    if event_type == "Near collision / risky approach":
        return 92
    if event_type == "Collision / bbox overlap":
        return 96
    if event_type == "Wrong-way movement":
        return 90
    if event_type == "Relative high-speed movement":
        return 87
    if event_type == "Sudden stop":
        return 84
    return 78


def _event_risk(event: TrafficEvent) -> str:
    risk_level = str(getattr(event, "risk_level", "") or "").lower()
    score = _risk_score(event)
    if risk_level in {"critical", "kritik"} or score >= 95:
        return "KRITIK"
    if risk_level in {"high", "yüksek", "yuksek"} or score >= 82:
        return "YUKSEK"
    if risk_level in {"medium", "orta"} or score >= 62:
        return "ORTA"
    return "DUSUK"


def _evidence_label(value: str) -> str:
    if value == "Generated":
        return "Olusturuldu"
    if value == "Pending":
        return "Bekliyor"
    return "Bekleniyor"


def _draw_evidence_header(image: np.ndarray, event: TrafficEvent) -> None:
    width = image.shape[1]
    title = f"{_label(event.event_type, EVENT_LABELS)} | Takip #{event.track_id} | {event.time_seconds:.2f} sn"
    subtitle = "Odaklanmis kanit karesi - insan incelemesi icin potansiyel davranis olayi"
    panel_h = 76
    panel = image.copy()
    cv2.rectangle(panel, (0, 0), (width, panel_h), (18, 25, 22), -1)
    cv2.addWeighted(panel, 0.78, image, 0.22, 0, dst=image)
    cv2.putText(image, title, (18, 30), cv2.FONT_HERSHEY_SIMPLEX, _fit_scale(title, width - 36, 0.72, 2), (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(image, subtitle, (18, 58), cv2.FONT_HERSHEY_SIMPLEX, _fit_scale(subtitle, width - 36, 0.52, 1), (205, 226, 218), 1, cv2.LINE_AA)


def _fit_scale(text: str, max_width: int, preferred: float, thickness: int) -> float:
    scale = preferred
    while scale > 0.35:
        text_width = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thickness)[0][0]
        if text_width <= max_width:
            return scale
        scale -= 0.05
    return 0.35
