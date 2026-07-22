from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from traffic_ai.reports import classify_traffic_behavior


DEFAULT_DATABASE_PATH = Path("database") / "trafficvision.db"


class TrafficDatabase:
    def __init__(self, path: Path | str = DEFAULT_DATABASE_PATH) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    display_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'viewer',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS login_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    success INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS videos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    video_name TEXT NOT NULL,
                    source_video TEXT NOT NULL UNIQUE,
                    label TEXT NOT NULL DEFAULT '',
                    scenario TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS analysis_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    video_name TEXT NOT NULL,
                    source_video TEXT NOT NULL,
                    duration_seconds REAL NOT NULL,
                    total_count INTEGER NOT NULL,
                    congestion_level TEXT NOT NULL,
                    event_count INTEGER NOT NULL,
                    counts_json TEXT NOT NULL,
                    output_video TEXT NOT NULL,
                    html_report TEXT NOT NULL,
                    json_report TEXT NOT NULL,
                    csv_report TEXT NOT NULL,
                    pdf_report TEXT NOT NULL DEFAULT '',
                    preview_image TEXT NOT NULL,
                    behavior_classification TEXT NOT NULL DEFAULT '',
                    diagnosis TEXT NOT NULL DEFAULT '',
                    event_summary TEXT NOT NULL DEFAULT '',
                    evidence_images TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS detected_objects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    analysis_run_id INTEGER NOT NULL,
                    class_name TEXT NOT NULL,
                    object_count INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (analysis_run_id) REFERENCES analysis_runs(id)
                );

                CREATE TABLE IF NOT EXISTS behavior_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    analysis_run_id INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    track_id INTEGER NOT NULL,
                    class_name TEXT NOT NULL,
                    frame_index INTEGER NOT NULL,
                    time_seconds REAL NOT NULL,
                    risk_level TEXT NOT NULL,
                    confidence_score REAL NOT NULL DEFAULT 0,
                    risk_score INTEGER NOT NULL DEFAULT 0,
                    description TEXT NOT NULL,
                    evidence_image TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (analysis_run_id) REFERENCES analysis_runs(id)
                );

                CREATE TABLE IF NOT EXISTS evidence_images (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    analysis_run_id INTEGER NOT NULL,
                    behavior_event_id INTEGER,
                    image_path TEXT NOT NULL,
                    caption TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (analysis_run_id) REFERENCES analysis_runs(id),
                    FOREIGN KEY (behavior_event_id) REFERENCES behavior_events(id)
                );

                CREATE TABLE IF NOT EXISTS reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    analysis_run_id INTEGER NOT NULL,
                    report_type TEXT NOT NULL,
                    report_path TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (analysis_run_id) REFERENCES analysis_runs(id)
                );
                """
            )
            self._ensure_analysis_columns(connection)
            self._ensure_behavior_event_columns(connection)
            self._backfill_behavior_event_scores(connection)
            self._backfill_child_tables(connection)
            existing_users = connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if existing_users == 0:
                self._ensure_seed_user(connection, "admin", "admin123", "TrafficVision Yöneticisi", "admin")
            else:
                self._ensure_seed_user(connection, "admin", "admin123", "TrafficVision Yöneticisi", "admin")
            self._ensure_seed_user(connection, "viewer", "viewer123", "TrafficVision Görüntüleyici", "viewer")

    def create_user(self, username: str, password: str, display_name: str = "") -> int:
        username = username.strip().lower()
        display_name = display_name.strip() or username
        if len(username) < 3:
            raise ValueError("Kullanıcı adı en az 3 karakter olmalıdır.")
        if len(password) < 6:
            raise ValueError("Şifre en az 6 karakter olmalıdır.")

        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO users (username, display_name, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (username, display_name, self.hash_password(password), "viewer", self._now()),
            )
            return int(cursor.lastrowid)

    def _ensure_seed_user(
        self,
        connection: sqlite3.Connection,
        username: str,
        password: str,
        display_name: str,
        role: str,
    ) -> None:
        exists = connection.execute(
            "SELECT id FROM users WHERE username = ? LIMIT 1",
            (username,),
        ).fetchone()
        if exists:
            return
        connection.execute(
            """
            INSERT INTO users (username, display_name, password_hash, role, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (username, display_name, self.hash_password(password), role, self._now()),
        )

    def authenticate(self, username: str, password: str) -> dict[str, Any] | None:
        username = username.strip().lower()
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, username, display_name, password_hash, role
                FROM users
                WHERE username = ?
                """,
                (username,),
            ).fetchone()
            success = bool(row and self.verify_password(password, row["password_hash"]))
            connection.execute(
                """
                INSERT INTO login_events (username, success, created_at)
                VALUES (?, ?, ?)
                """,
                (username, int(success), self._now()),
            )
            if not success:
                return None
            return {
                "id": row["id"],
                "username": row["username"],
                "display_name": row["display_name"],
                "role": row["role"],
            }

    def record_analysis_result(self, user_id: int | None, result: Any, source_video: Path | str) -> int:
        classification, behavior_classification, diagnosis = classify_traffic_behavior(
            result.congestion_level,
            result.events,
        )
        event_summary = self._event_summary(result.events)
        evidence_images = "|".join(event.evidence_image for event in result.events if event.evidence_image)
        clear_summary = self._analysis_summary_fields(
            behavior_classification,
            result.events,
            event_summary,
            result.html_report,
        )
        with self._connect() as connection:
            self._upsert_video(
                connection,
                video_name=result.video_name,
                source_video=str(source_video),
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
                    user_id,
                    result.video_name,
                    str(source_video),
                    float(result.duration_seconds),
                    int(result.total_count),
                    result.congestion_level,
                    len(result.events),
                    json.dumps(result.counts, ensure_ascii=False),
                    result.output_video,
                    result.html_report,
                    result.json_report,
                    result.csv_report,
                    getattr(result, "pdf_report", ""),
                    result.preview_image,
                    behavior_classification,
                    diagnosis,
                    event_summary,
                    evidence_images,
                    clear_summary["predicted_class"],
                    clear_summary["risk_level"],
                    clear_summary["confidence_score"],
                    clear_summary["main_event_type"],
                    clear_summary["event_time"],
                    clear_summary["track_ids"],
                    clear_summary["reason_short"],
                    clear_summary["reason_detail"],
                    clear_summary["evidence_path"],
                    clear_summary["report_path"],
                    self._now(),
                ),
            )
            run_id = int(cursor.lastrowid)
            self._record_detected_objects(connection, run_id, result.counts)
            self._record_behavior_events(connection, run_id, result.events)
            self._record_reports(
                connection,
                run_id,
                {
                    "html": result.html_report,
                    "json": result.json_report,
                    "csv": result.csv_report,
                    "pdf": getattr(result, "pdf_report", ""),
                    "video": result.output_video,
                    "preview": result.preview_image,
                },
            )
            return run_id

    def sync_dataset_summary(self, summary_path: Path | str = Path("reports") / "dataset_summary.csv") -> int:
        summary_path = Path(summary_path)
        if not summary_path.exists():
            return 0
        inserted = 0
        with summary_path.open(newline="", encoding="utf-8-sig") as file, self._connect() as connection:
            for row in csv.DictReader(file):
                video_name = row.get("video_name", "")
                html_report = row.get("html_report", "")
                if not video_name or not html_report:
                    continue
                exists = connection.execute(
                    """
                    SELECT id FROM analysis_runs
                    WHERE video_name = ? AND html_report = ?
                    LIMIT 1
                    """,
                    (video_name, html_report),
                ).fetchone()
                if exists:
                    continue
                self._upsert_video(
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
                        created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        None,
                        video_name,
                        row.get("source_video", ""),
                        0.0,
                        int(row.get("total_count") or 0),
                        row.get("congestion_level", ""),
                        int(row.get("behavior_events") or 0),
                        "{}",
                        row.get("output_video", ""),
                        html_report,
                        row.get("json_report", ""),
                        row.get("csv_report", ""),
                        row.get("pdf_report", ""),
                        row.get("preview_image", ""),
                        row.get("behavior_classification", ""),
                        row.get("diagnosis", ""),
                        row.get("event_summary", ""),
                        row.get("evidence_images", ""),
                        self._now(),
                    ),
                )
                run_id = int(cursor.lastrowid)
                self._record_reports(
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
                self._record_summary_events(connection, run_id, row)
                inserted += 1
        return inserted

    def latest_analysis_runs(self, limit: int = 5) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT analysis_runs.*, users.display_name
                FROM analysis_runs
                LEFT JOIN users ON users.id = analysis_runs.user_id
                ORDER BY analysis_runs.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def analysis_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT analysis_runs.*, users.display_name
                FROM analysis_runs
                LEFT JOIN users ON users.id = analysis_runs.user_id
                ORDER BY analysis_runs.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def analysis_run(self, run_id: int) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT analysis_runs.*, users.display_name
                FROM analysis_runs
                LEFT JOIN users ON users.id = analysis_runs.user_id
                WHERE analysis_runs.id = ?
                """,
                (run_id,),
            ).fetchone()
            return dict(row) if row else None

    def dashboard_stats(self) -> dict[str, Any]:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT
                    COUNT(*) AS total_runs,
                    COALESCE(SUM(total_count), 0) AS total_objects,
                    COALESCE(SUM(event_count), 0) AS total_events,
                    COALESCE(SUM(CASE WHEN behavior_classification = 'Anormal' THEN 1 ELSE 0 END), 0) AS anormal_runs,
                    COALESCE(SUM(CASE WHEN behavior_classification = 'Normal' THEN 1 ELSE 0 END), 0) AS normal_runs
                FROM analysis_runs
                """
            ).fetchone()
            return dict(row)

    def recent_login_events(self, limit: int = 8) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT username, success, created_at
                FROM login_events
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def behavior_events(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    behavior_events.*,
                    analysis_runs.video_name,
                    analysis_runs.behavior_classification
                FROM behavior_events
                JOIN analysis_runs ON analysis_runs.id = behavior_events.analysis_run_id
                ORDER BY behavior_events.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def analysis_behavior_events(self, run_id: int) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    behavior_events.*,
                    analysis_runs.video_name,
                    analysis_runs.behavior_classification
                FROM behavior_events
                JOIN analysis_runs ON analysis_runs.id = behavior_events.analysis_run_id
                WHERE behavior_events.analysis_run_id = ?
                ORDER BY behavior_events.time_seconds, behavior_events.id
                """,
                (run_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def report_rows(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT reports.*, analysis_runs.video_name, analysis_runs.behavior_classification
                FROM reports
                JOIN analysis_runs ON analysis_runs.id = reports.analysis_run_id
                ORDER BY reports.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def table_counts(self) -> dict[str, int]:
        tables = [
            "users",
            "videos",
            "analysis_runs",
            "detected_objects",
            "behavior_events",
            "evidence_images",
            "reports",
            "login_events",
        ]
        with self._connect() as connection:
            return {
                table: int(connection.execute(f"SELECT COUNT(1) FROM {table}").fetchone()[0])
                for table in tables
            }

    def _ensure_analysis_columns(self, connection: sqlite3.Connection) -> None:
        existing = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(analysis_runs)").fetchall()
        }
        required = {
            "behavior_classification": "TEXT NOT NULL DEFAULT ''",
            "diagnosis": "TEXT NOT NULL DEFAULT ''",
            "event_summary": "TEXT NOT NULL DEFAULT ''",
            "evidence_images": "TEXT NOT NULL DEFAULT ''",
            "pdf_report": "TEXT NOT NULL DEFAULT ''",
            "predicted_class": "TEXT NOT NULL DEFAULT ''",
            "risk_level": "TEXT NOT NULL DEFAULT ''",
            "confidence_score": "REAL NOT NULL DEFAULT 0",
            "main_event_type": "TEXT NOT NULL DEFAULT ''",
            "event_time": "REAL NOT NULL DEFAULT 0",
            "track_ids": "TEXT NOT NULL DEFAULT ''",
            "reason_short": "TEXT NOT NULL DEFAULT ''",
            "reason_detail": "TEXT NOT NULL DEFAULT ''",
            "evidence_path": "TEXT NOT NULL DEFAULT ''",
            "report_path": "TEXT NOT NULL DEFAULT ''",
        }
        for name, definition in required.items():
            if name not in existing:
                connection.execute(f"ALTER TABLE analysis_runs ADD COLUMN {name} {definition}")

    def _ensure_behavior_event_columns(self, connection: sqlite3.Connection) -> None:
        existing = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(behavior_events)").fetchall()
        }
        required = {
            "confidence_score": "REAL NOT NULL DEFAULT 0",
            "risk_score": "INTEGER NOT NULL DEFAULT 0",
        }
        for name, definition in required.items():
            if name not in existing:
                connection.execute(f"ALTER TABLE behavior_events ADD COLUMN {name} {definition}")

    def _backfill_behavior_event_scores(self, connection: sqlite3.Connection) -> None:
        rows = connection.execute(
            """
            SELECT id, event_type, risk_level, confidence_score, risk_score
            FROM behavior_events
            WHERE risk_score = 0 OR confidence_score = 0 OR risk_level = ''
            """
        ).fetchall()
        for row in rows:
            event_type = str(row["event_type"] or "")
            risk_score = int(row["risk_score"] or 0) or self._event_risk_score(event_type)
            confidence = float(row["confidence_score"] or 0) or float(self._event_confidence(event_type))
            risk_level = str(row["risk_level"] or "") or self._risk_level(event_type)
            if event_type == "Sudden stop" and risk_level in {"Orta", "Medium"}:
                risk_level = "Yüksek"
            connection.execute(
                """
                UPDATE behavior_events
                SET risk_level = ?, confidence_score = ?, risk_score = ?
                WHERE id = ?
                """,
                (risk_level, confidence, risk_score, int(row["id"])),
            )

    def _backfill_child_tables(self, connection: sqlite3.Connection) -> None:
        rows = connection.execute("SELECT * FROM analysis_runs").fetchall()
        for row in rows:
            run_id = int(row["id"])
            self._upsert_video(
                connection,
                video_name=row["video_name"],
                source_video=row["source_video"],
            )
            if not self._has_rows(connection, "reports", run_id):
                self._record_reports(
                    connection,
                    run_id,
                    {
                        "html": row["html_report"],
                        "json": row["json_report"],
                        "csv": row["csv_report"],
                        "pdf": row["pdf_report"],
                        "video": row["output_video"],
                        "preview": row["preview_image"],
                    },
                )
            if not self._has_rows(connection, "detected_objects", run_id):
                try:
                    counts = json.loads(row["counts_json"] or "{}")
                except json.JSONDecodeError:
                    counts = {}
                if not counts:
                    counts = self._counts_from_csv(row["csv_report"])
                self._record_detected_objects(connection, run_id, counts)
            if not self._has_rows(connection, "behavior_events", run_id):
                self._backfill_events_from_json(connection, row)

    def _backfill_events_from_json(self, connection: sqlite3.Connection, row: sqlite3.Row) -> None:
        json_report = row["json_report"]
        if not json_report:
            return
        path = Path(json_report)
        if not path.exists():
            return
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        run_id = int(row["id"])
        for event in payload.get("events", []):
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
                    confidence_score,
                    risk_score,
                    description,
                    evidence_image,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    event.get("event_type", ""),
                    int(event.get("track_id") or 0),
                    event.get("class_name", ""),
                    int(event.get("frame_index") or 0),
                    float(event.get("time_seconds") or 0.0),
                    event.get("risk_level") or self._risk_level(event.get("event_type", "")),
                    float(event.get("confidence_score") or self._event_confidence(event.get("event_type", ""))),
                    int(event.get("risk_score") or self._event_risk_score(event.get("event_type", ""))),
                    event.get("description", ""),
                    event.get("evidence_image", ""),
                    self._now(),
                ),
            )
            event_id = int(cursor.lastrowid)
            evidence_image = event.get("evidence_image", "")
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
                    (run_id, event_id, evidence_image, event.get("description", ""), self._now()),
                )

    @staticmethod
    def _counts_from_csv(csv_report: str) -> dict[str, int]:
        if not csv_report:
            return {}
        path = Path(csv_report)
        if not path.exists():
            return {}
        counts: dict[str, int] = {}
        try:
            with path.open(newline="", encoding="utf-8-sig") as file:
                for row in csv.DictReader(file):
                    if row.get("bölüm") != "sayım":
                        continue
                    name = row.get("ad", "unknown") or "unknown"
                    value = row.get("değer", "0") or "0"
                    counts[name] = int(float(value))
        except (OSError, ValueError):
            return {}
        return counts

    @staticmethod
    def _has_rows(connection: sqlite3.Connection, table: str, run_id: int) -> bool:
        row = connection.execute(
            f"SELECT 1 FROM {table} WHERE analysis_run_id = ? LIMIT 1",
            (run_id,),
        ).fetchone()
        return row is not None

    @staticmethod
    def hash_password(password: str) -> str:
        salt = secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 260000)
        return f"pbkdf2_sha256${salt}${digest.hex()}"

    @staticmethod
    def verify_password(password: str, password_hash: str) -> bool:
        try:
            algorithm, salt, expected = password_hash.split("$", 2)
        except ValueError:
            return False
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 260000)
        return secrets.compare_digest(digest.hex(), expected)

    @staticmethod
    def _event_summary(events: Any) -> str:
        if not events:
            return "Riskli davranış olayı tespit edilmedi"
        labels = {
            "Wrong-way movement": "Potansiyel ters yön davranışı",
            "Sudden stop": "Potansiyel ani duruş davranışı",
            "Relative high-speed movement": "Potansiyel göreli yüksek hız davranışı",
            "Near collision / risky approach": "Potansiyel riskli yaklaşma",
            "Collision / bbox overlap": "Potansiyel çarpışma / kutu örtüşmesi",
        }
        counts: dict[str, int] = {}
        for event in events:
            event_name = labels.get(event.event_type, event.event_type)
            counts[event_name] = counts.get(event_name, 0) + 1
        return ", ".join(f"{name}: {count}" for name, count in sorted(counts.items()))

    def _analysis_summary_fields(
        self,
        predicted_class: str,
        events: Any,
        event_summary: str,
        report_path: str,
    ) -> dict[str, Any]:
        if not events:
            return {
                "predicted_class": predicted_class,
                "risk_level": "Düşük",
                "confidence_score": 92.0,
                "main_event_type": "",
                "event_time": 0.0,
                "track_ids": "",
                "reason_short": "Riskli davranış olayı tespit edilmedi.",
                "reason_detail": "Analiz edilen videoda riskli yaklaşma, ters yön, ani duruş veya göreli yüksek hız davranışı bulunmadı.",
                "evidence_path": "",
                "report_path": report_path,
            }

        main_event = max(
            events,
            key=lambda event: (
                int(getattr(event, "risk_score", 0) or self._event_risk_score(event.event_type)),
                self._event_priority(event.event_type),
                float(event.time_seconds),
            ),
        )
        pair_ids = self._paired_track_ids(main_event.description, str(main_event.track_id))
        track_ids = f"#{main_event.track_id}"
        if pair_ids:
            track_ids += " - #" + pair_ids[0]
        reason_detail = self._clear_event_reason(main_event)
        return {
            "predicted_class": predicted_class,
            "risk_level": (
                (getattr(main_event, "risk_level", "") or self._risk_level(main_event.event_type))
                if predicted_class == "Anormal"
                else "Düşük"
            ),
            "confidence_score": float(
                (getattr(main_event, "confidence_score", 0) or self._event_confidence(main_event.event_type))
                if predicted_class == "Anormal"
                else min(float(getattr(main_event, "confidence_score", 70.0) or 70.0), 74.0)
            ),
            "main_event_type": self._display_event_type(main_event.event_type),
            "event_time": float(main_event.time_seconds),
            "track_ids": track_ids,
            "reason_short": f"Ana olay: {self._display_event_type(main_event.event_type)}",
            "reason_detail": reason_detail or event_summary,
            "evidence_path": main_event.evidence_image,
            "report_path": report_path,
        }

    @staticmethod
    def _event_priority(event_type: str) -> int:
        if event_type == "Collision / bbox overlap":
            return 5
        if event_type == "Near collision / risky approach":
            return 4
        if event_type == "Wrong-way movement":
            return 3
        if event_type == "Sudden stop":
            return 2
        if event_type == "Relative high-speed movement":
            return 1
        return 0

    @staticmethod
    def _event_confidence(event_type: str) -> int:
        if event_type == "Collision / bbox overlap":
            return 94
        if event_type == "Near collision / risky approach":
            return 92
        if event_type == "Wrong-way movement":
            return 90
        if event_type == "Relative high-speed movement":
            return 87
        if event_type == "Sudden stop":
            return 84
        return 78

    @staticmethod
    def _event_risk_score(event_type: str) -> int:
        text = event_type.lower()
        if "critical" in text or "kaza" in text or "crash" in text:
            return 98
        if "collision" in text or "wrong" in text:
            return 92
        if "sudden" in text:
            return 88
        if "speed" in text or "hız" in text or "hiz" in text:
            return 84
        return 58

    @staticmethod
    def _display_event_type(event_type: str) -> str:
        labels = {
            "Collision / bbox overlap": "Potansiyel çarpışma / kutu örtüşmesi",
            "Near collision / risky approach": "Potansiyel riskli yaklaşma",
            "Relative high-speed movement": "Göreli yüksek hız davranışı",
            "Wrong-way movement": "Ters yön davranışı",
            "Sudden stop": "Ani duruş davranışı",
        }
        return labels.get(event_type, event_type)

    @staticmethod
    def _paired_track_ids(description: str, track_id: str) -> list[str]:
        import re

        return [value for value in re.findall(r"ID\s+(\d+)", description) if value != track_id]

    @staticmethod
    def _description_value(description: str, key: str) -> str:
        import re

        match = re.search(rf"{re.escape(key)}=([0-9.]+)", description, flags=re.IGNORECASE)
        return match.group(1) if match else ""

    def _clear_event_reason(self, event: Any) -> str:
        if event.event_type == "Near collision / risky approach":
            pair_ids = self._paired_track_ids(event.description, str(event.track_id))
            pair_text = f" ve Araç #{pair_ids[0]}" if pair_ids else ""
            current_distance = self._description_value(event.description, "mesafe")
            previous_distance = self._description_value(event.description, "önceki")
            closing = self._description_value(event.description, "yaklaşma")
            if current_distance and previous_distance:
                text = (
                    f"Araç #{event.track_id}{pair_text}, {event.time_seconds:.2f} saniyede aralarındaki mesafeyi "
                    f"{previous_distance}px seviyesinden {current_distance}px seviyesine düşürdü."
                )
                if closing:
                    text += f" Yaklaşma miktarı: {closing}px."
                return text
        return event.description

    def _upsert_video(
        self,
        connection: sqlite3.Connection,
        video_name: str,
        source_video: str,
        label: str = "",
        scenario: str = "",
        source: str = "",
        description: str = "",
    ) -> None:
        if not source_video:
            return
        connection.execute(
            """
            INSERT INTO videos (video_name, source_video, label, scenario, source, description, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_video) DO UPDATE SET
                video_name = excluded.video_name,
                label = CASE WHEN excluded.label != '' THEN excluded.label ELSE videos.label END,
                scenario = CASE WHEN excluded.scenario != '' THEN excluded.scenario ELSE videos.scenario END,
                source = CASE WHEN excluded.source != '' THEN excluded.source ELSE videos.source END,
                description = CASE WHEN excluded.description != '' THEN excluded.description ELSE videos.description END
            """,
            (video_name, source_video, label, scenario, source, description, self._now()),
        )

    def _record_detected_objects(
        self,
        connection: sqlite3.Connection,
        run_id: int,
        counts: dict[str, int],
    ) -> None:
        for class_name, object_count in counts.items():
            connection.execute(
                """
                INSERT INTO detected_objects (analysis_run_id, class_name, object_count, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (run_id, class_name, int(object_count), self._now()),
            )

    def _record_behavior_events(
        self,
        connection: sqlite3.Connection,
        run_id: int,
        events: Any,
    ) -> None:
        for event in events:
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
                    confidence_score,
                    risk_score,
                    description,
                    evidence_image,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    event.event_type,
                    int(event.track_id),
                    event.class_name,
                    int(event.frame_index),
                    float(event.time_seconds),
                    getattr(event, "risk_level", "") or self._risk_level(event.event_type),
                    float(getattr(event, "confidence_score", 0) or self._event_confidence(event.event_type)),
                    int(getattr(event, "risk_score", 0) or self._event_risk_score(event.event_type)),
                    event.description,
                    event.evidence_image,
                    self._now(),
                ),
            )
            event_id = int(cursor.lastrowid)
            if event.evidence_image:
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
                    (run_id, event_id, event.evidence_image, event.description, self._now()),
                )

    def _record_summary_events(
        self,
        connection: sqlite3.Connection,
        run_id: int,
        row: dict[str, str],
    ) -> None:
        event_count = int(row.get("behavior_events") or 0)
        if event_count <= 0:
            return
        summary = row.get("event_summary", "Potansiyel riskli davranış olayı tespit edildi")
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
                confidence_score,
                risk_score,
                description,
                evidence_image,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                "Veri seti özet olayı",
                0,
                "unknown",
                0,
                0.0,
                self._risk_level(summary),
                float(self._event_confidence(summary)),
                int(self._event_risk_score(summary)),
                summary,
                "",
                self._now(),
            ),
        )
        event_id = int(cursor.lastrowid)
        for image_path in str(row.get("evidence_images", "")).split("|"):
            if not image_path:
                continue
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
                (run_id, event_id, image_path, summary, self._now()),
            )

    def _record_reports(
        self,
        connection: sqlite3.Connection,
        run_id: int,
        reports: dict[str, str],
    ) -> None:
        for report_type, report_path in reports.items():
            if not report_path:
                continue
            connection.execute(
                """
                INSERT INTO reports (analysis_run_id, report_type, report_path, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (run_id, report_type, report_path, self._now()),
            )

    @staticmethod
    def _risk_level(event_type: str) -> str:
        text = event_type.lower()
        if "critical" in text or "kaza" in text or "crash" in text:
            return "Kritik"
        if "collision" in text or "wrong" in text:
            return "Yüksek"
        if "sudden" in text or "ani duruş" in text or "ani durus" in text:
            return "Yüksek"
        if "high-speed" in text or "heavy" in text:
            return "Orta"
        return "Düşük"

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")
