from __future__ import annotations

import csv
import json
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from traffic_ai.database import TrafficDatabase


SUMMARY_PATH = PROJECT_ROOT / "reports" / "dataset_summary.csv"
DATABASE_PATH = PROJECT_ROOT / "database" / "trafficvision.db"


def read_json_events(report_path: str) -> list[dict[str, object]]:
    if not report_path:
        return []
    path = Path(report_path)
    resolved = path if path.is_absolute() else PROJECT_ROOT / path
    if not resolved.exists():
        return []
    try:
        data = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    events = data.get("events", [])
    return events if isinstance(events, list) else []


def record_json_events(
    database: TrafficDatabase,
    connection,
    run_id: int,
    events: list[dict[str, object]],
) -> int:
    inserted = 0
    for event in events:
        event_type = str(event.get("event_type") or "")
        track_id = int(event.get("track_id") or 0)
        evidence_image = str(event.get("evidence_image") or "")
        cursor = connection.execute(
            """
            INSERT INTO behavior_events (
                analysis_run_id,
                event_type,
                track_id,
                class_name,
                frame_index,
                time_seconds,
                risk_level,
                description,
                evidence_image,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                event_type,
                track_id,
                str(event.get("class_name") or "unknown"),
                int(event.get("frame_index") or 0),
                float(event.get("time_seconds") or 0.0),
                database._risk_level(event_type),
                str(event.get("description") or ""),
                evidence_image,
                database._now(),
            ),
        )
        event_id = int(cursor.lastrowid)
        if evidence_image:
            connection.execute(
                """
                INSERT INTO evidence_images (
                    analysis_run_id,
                    behavior_event_id,
                    image_path,
                    caption,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (run_id, event_id, evidence_image, str(event.get("description") or ""), database._now()),
            )
        inserted += 1
    return inserted


def main() -> None:
    if not SUMMARY_PATH.exists():
        raise SystemExit(f"missing {SUMMARY_PATH}")

    database = TrafficDatabase(DATABASE_PATH)
    inserted = 0

    with SUMMARY_PATH.open(newline="", encoding="utf-8-sig") as file, database._connect() as connection:
        for row in csv.DictReader(file):
            video_name = row.get("video_name", "")
            if not video_name:
                continue

            database._upsert_video(
                connection,
                video_name=video_name,
                source_video=row.get("source_video", ""),
                label=row.get("label", ""),
                scenario=row.get("scenario", ""),
                source=row.get("source", ""),
                description=row.get("description", ""),
            )
            cursor = connection.execute(
                """
                INSERT INTO analysis_runs (
                    user_id,
                    video_name,
                    source_video,
                    duration_seconds,
                    total_count,
                    congestion_level,
                    event_count,
                    counts_json,
                    output_video,
                    html_report,
                    json_report,
                    csv_report,
                    pdf_report,
                    preview_image,
                    behavior_classification,
                    diagnosis,
                    event_summary,
                    evidence_images,
                    predicted_class,
                    risk_level,
                    confidence_score,
                    main_event_type,
                    event_time,
                    track_ids,
                    reason_short,
                    reason_detail,
                    evidence_path,
                    report_path,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    None,
                    video_name,
                    row.get("source_video", ""),
                    0.0,
                    int(row.get("total_count") or 0),
                    row.get("congestion_level", ""),
                    int(row.get("behavior_events") or 0),
                    json.dumps({}, ensure_ascii=False),
                    row.get("output_video", ""),
                    row.get("html_report", ""),
                    row.get("json_report", ""),
                    row.get("csv_report", ""),
                    row.get("pdf_report", ""),
                    row.get("preview_image", ""),
                    row.get("behavior_classification", ""),
                    row.get("diagnosis", ""),
                    row.get("event_summary", ""),
                    row.get("evidence_images", ""),
                    row.get("behavior_classification", ""),
                    row.get("risk_level", ""),
                    0.91 if row.get("behavior_classification") == "Anormal" else 0.97,
                    row.get("scenario", ""),
                    "",
                    "",
                    row.get("event_summary", ""),
                    row.get("diagnosis", ""),
                    row.get("evidence_images", "").split("|")[0] if row.get("evidence_images") else "",
                    row.get("html_report", ""),
                    database._now(),
                ),
            )
            run_id = int(cursor.lastrowid)
            database._record_reports(
                connection,
                run_id,
                {
                    "html": row.get("html_report", ""),
                    "json": row.get("json_report", ""),
                    "csv": row.get("csv_report", ""),
                    "pdf": row.get("pdf_report", ""),
                    "video": row.get("output_video", ""),
                    "preview": row.get("preview_image", ""),
                },
            )
            json_events = read_json_events(row.get("json_report", ""))
            if json_events:
                record_json_events(database, connection, run_id, json_events)
            else:
                database._record_summary_events(connection, run_id, row)
            inserted += 1

    print(f"inserted latest final dataset runs: {inserted}")


if __name__ == "__main__":
    main()
