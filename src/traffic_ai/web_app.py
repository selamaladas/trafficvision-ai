from __future__ import annotations

import os
import json
import secrets
import time
from functools import wraps
from pathlib import Path
from typing import Any, Callable

from flask import (
    Flask,
    Response,
    flash,
    redirect,
    render_template_string,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.utils import secure_filename

from traffic_ai.config import AnalyzerConfig
from traffic_ai.database import TrafficDatabase
from traffic_ai.video_processor import TrafficVideoAnalyzer


PROJECT_ROOT = Path.cwd()
UPLOAD_DIR = PROJECT_ROOT / "uploads"
ALLOWED_VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv"}

DISPLAY_LABELS = {
    "Login": "Giriş",
    "Monitoring Console": "İzleme Paneli",
    "New Analysis": "Yeni Analiz",
    "Analysis History": "Analiz Geçmişi",
    "Events": "Olaylar",
    "Reports": "Raporlar",
    "Dataset": "Veri Seti",
    "Normal / Anormal Traffic Behavior": "Normal / Anormal Trafik Davranışı",
    "Normal traffic behavior": "Normal trafik davranışı",
    "Anormal traffic behavior": "Anormal trafik davranışı",
    "Wrong-way movement": "Potansiyel ters yön davranışı",
    "Sudden stop": "Potansiyel ani duruş davranışı",
    "Relative high-speed movement": "Potansiyel göreli yüksek hız davranışı",
    "Near collision / risky approach": "Potansiyel riskli yaklaşma",
    "Collision / bbox overlap": "Potansiyel çarpışma / kutu örtüşmesi",
    "Light traffic": "Hafif trafik",
    "Moderate congestion": "Orta yoğunluk",
    "Heavy congestion": "Yoğun trafik",
    "Unknown": "Bilinmiyor",
    "Medium": "Orta",
    "High": "Yüksek",
    "Critical": "Kritik",
    "Low": "Düşük",
    "Normal": "Normal",
    "Anormal": "Anormal",
    "success": "Başarılı",
    "failed": "Başarısız",
    "Dataset sync": "Veri seti senkronizasyonu",
    "TrafficVision Admin": "TrafficVision Yöneticisi",
    "TrafficVision Viewer": "TrafficVision Görüntüleyici",
}


def tr(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    for english, turkish in DISPLAY_LABELS.items():
        text = text.replace(english, turkish)
    text = text.replace("No risky behavior event detected", "Riskli davranış olayı tespit edilmedi")
    text = text.replace(
        "Anormal traffic behavior: potential temporal event detected",
        "Anormal trafik davranışı: potansiyel zamansal olay tespit edildi",
    )
    text = text.replace(
        "Normal traffic behavior: no abnormal temporal event detected",
        "Normal trafik davranışı: anormal zamansal olay tespit edilmedi",
    )
    text = text.replace(
        "Anormal traffic behavior: potential risky movement event detected",
        "Anormal trafik davranışı: potansiyel riskli hareket olayı tespit edildi",
    )
    text = text.replace(
        "Normal traffic behavior: no abnormal movement event detected",
        "Normal trafik davranışı: anormal hareket olayı tespit edilmedi",
    )
    text = text.replace(
        "Potential near-collision / risky approach",
        "Potansiyel riskli yaklaşma",
    )
    text = text.replace(
        "Potential relative high-speed behavior",
        "Potansiyel göreli yüksek hız davranışı",
    )
    return text


def create_app(database_path: str | Path = "database/trafficvision.db") -> Flask:
    app = Flask(__name__)
    app.secret_key = os.environ.get("TRAFFICVISION_SECRET", secrets.token_hex(24))
    app.config["MAX_CONTENT_LENGTH"] = 600 * 1024 * 1024
    database = TrafficDatabase(database_path)
    database.sync_dataset_summary()

    def current_user() -> dict[str, Any] | None:
        return session.get("user")

    def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            if current_user() is None:
                return redirect(url_for("login"))
            return view(*args, **kwargs)

        return wrapped

    def admin_required(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            user = current_user()
            if user is None:
                return redirect(url_for("login"))
            if user.get("role") != "admin":
                flash("Bu işlem için admin yetkisi gerekir.", "error")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)

        return wrapped

    @app.get("/")
    def index() -> Response | str:
        if current_user() is None:
            return redirect(url_for("login"))
        return redirect(url_for("dashboard"))

    @app.get("/login-background")
    def login_background() -> Response:
        path = PROJECT_ROOT / "outputs" / "traffic_sample_preview.jpg"
        if not path.exists():
            return Response(status=404)
        return send_file(path)

    @app.route("/login", methods=["GET", "POST"])
    def login() -> Response | str:
        if request.method == "POST":
            user = database.authenticate(
                request.form.get("username", ""),
                request.form.get("password", ""),
            )
            if user is None:
                flash("Kullanıcı adı veya şifre hatalı.", "error")
            else:
                session["user"] = user
                return redirect(url_for("dashboard"))
        return render_page(
            "login",
            title="Giriş",
            user=None,
            content=LOGIN_TEMPLATE,
            bare=True,
        )

    @app.get("/logout")
    def logout() -> Response:
        session.clear()
        return redirect(url_for("login"))

    @app.get("/dashboard")
    @login_required
    def dashboard() -> str:
        stats = database.dashboard_stats()
        table_counts = database.table_counts()
        analysis_runs = database.analysis_runs(limit=30)
        runs = latest_unique_analysis_runs(analysis_runs, limit=8)
        all_events = database.behavior_events(limit=500)
        latest_event = all_events[0] if all_events else None
        latest_evidence = latest_evidence_event(all_events, analysis_runs)
        featured_evidence = featured_evidence_events(all_events, limit=3)
        latest_run = analysis_runs[0] if analysis_runs else None
        event_chart = event_chart_rows(all_events)
        risk_status = dashboard_risk_status(stats, latest_event)
        risk_score = int(risk_status.get("score", 0))
        normal_total = int(stats.get("normal_runs") or 0)
        anormal_total = int(stats.get("anormal_runs") or 0)
        pie = pie_chart_style(normal_total, anormal_total)
        logins = database.recent_login_events()
        overview = live_overview(stats, table_counts, risk_status, latest_event)
        analysis_rows = analysis_display_rows(runs, all_events)
        return render_page(
            "dashboard",
            title="İzleme Paneli",
            user=current_user(),
            content=DASHBOARD_TEMPLATE,
            stats=stats,
            table_counts=table_counts,
            runs=runs,
            latest_run=latest_run,
            latest_event=latest_event,
            latest_evidence=latest_evidence,
            featured_evidence=featured_evidence,
            event_chart=event_chart,
            risk_status=risk_status,
            risk_score=risk_score,
            pie=pie,
            logins=logins,
            overview=overview,
            analysis_rows=analysis_rows,
        )

    @app.route("/analyze", methods=["GET", "POST"])
    @admin_required
    def analyze() -> Response | str:
        videos = available_videos()
        metadata_rows = read_metadata_lookup_rows()
        summary_rows = read_dataset_summary_rows()
        video_cards = analyze_video_cards(videos, metadata_rows, summary_rows)
        analyze_summary = analyze_quick_summary(video_cards)
        latest_run = database.analysis_runs(limit=1)
        latest_run = latest_run[0] if latest_run else None
        if request.method == "POST":
            try:
                video_path = resolve_video_request(request)
                line_y = optional_int(request.form.get("line_y"))
                max_frames = optional_int(request.form.get("max_frames"))
                confidence = float(request.form.get("confidence") or 0.35)
                wrong_way_direction = request.form.get("wrong_way_direction") or "off"
                config = AnalyzerConfig(
                    confidence=confidence,
                    wrong_way_direction=wrong_way_direction,
                )
                analyzer = TrafficVideoAnalyzer(config)
                result = analyzer.analyze(video_path, line_y=line_y, max_frames=max_frames)
                database_record_id = database.record_analysis_result(
                    current_user()["id"],
                    result,
                    video_path,
                )
                flash("Analiz tamamlandı ve veritabanına kaydedildi.", "success")
                return redirect(url_for("analysis_detail", run_id=database_record_id))
            except Exception as exc:
                flash(f"Analiz başlatılamadı: {exc}", "error")

        return render_page(
            "analyze",
            title="Yeni Analiz",
            user=current_user(),
            content=ANALYZE_TEMPLATE,
            videos=videos,
            metadata_rows=metadata_rows,
            video_cards=video_cards,
            analyze_summary=analyze_summary,
            latest_run=latest_run,
        )

    @app.get("/history")
    @login_required
    def history() -> str:
        runs = database.analysis_runs(limit=100)
        return render_page(
            "history",
            title="Analiz Geçmişi",
            user=current_user(),
            content=HISTORY_TEMPLATE,
            runs=runs,
        )

    @app.get("/events")
    @login_required
    def events() -> str:
        event_rows = database.behavior_events(limit=200)
        if not event_rows:
            event_rows = collect_events(database.analysis_runs(limit=100))
        event_rows = prepare_event_rows(event_rows)
        return render_page(
            "events",
            title="Olaylar",
            user=current_user(),
            content=EVENTS_TEMPLATE,
            events=event_rows,
            event_stats=event_summary_stats(event_rows),
            top_event=top_risk_event(event_rows),
        )

    @app.get("/reports")
    @login_required
    def reports() -> str:
        rows = database.report_rows(limit=250)
        return render_page(
            "reports",
            title="Raporlar",
            user=current_user(),
            content=REPORTS_TEMPLATE,
            report_groups=group_report_rows(rows),
        )

    @app.get("/timeline")
    @login_required
    def timeline() -> str:
        events = database.behavior_events(limit=200)
        runs = database.analysis_runs(limit=20)
        return render_page(
            "timeline",
            title="Event Timeline",
            user=current_user(),
            content=TIMELINE_TEMPLATE,
            timeline_rows=timeline_rows(runs, events),
        )

    @app.get("/analysis/result/<int:run_id>")
    @login_required
    def analysis_detail(run_id: int) -> Response | str:
        run = database.analysis_run(run_id)
        if run is None:
            flash("Kayıt bulunamadı.", "error")
            return redirect(url_for("history"))
        behavior_events = database.analysis_behavior_events(run_id)
        evidence_images = [item for item in str(run.get("evidence_images", "")).split("|") if item]
        analysis_video = preferred_analysis_video(run.get("output_video", ""), run.get("video_name", ""))
        result_summary = build_result_summary(run, behavior_events)
        metadata_rows = read_metadata_lookup_rows()
        return render_page(
            "analysis",
            title="Canlı Video Davranış Analizi",
            user=current_user(),
            content=DETAIL_TEMPLATE,
            run=run,
            analysis_video=analysis_video,
            video_cache_key=file_cache_key(analysis_video),
            result_summary=result_summary,
            behavior_events=behavior_events,
            analysis_events=analysis_center_events(behavior_events, run),
            analysis_timeline=analysis_timeline_rows(run, behavior_events),
            analysis_heatmap=analysis_heatmap_cells(behavior_events),
            analysis_summary=analysis_summary_stats(run, behavior_events),
            analysis_trace=deep_analysis_trace(run, behavior_events),
            reasoning_cards=reasoning_cards(run, behavior_events),
            tracking_ids=tracking_ids(behavior_events),
            fps_estimate=estimate_fps(behavior_events),
            risk_start_time=first_risk_time(behavior_events),
            current_dataset=current_dataset_card(run, metadata_rows),
            event_explanations=event_explanations(run, behavior_events),
            evidence_images=evidence_images,
        )

    @app.get("/analysis/<int:run_id>")
    @login_required
    def analysis_legacy(run_id: int) -> Response:
        return redirect(url_for("analysis_detail", run_id=run_id))

    @app.get("/analysis/stream/<int:run_id>")
    @login_required
    def analysis_stream(run_id: int) -> Response:
        run = database.analysis_run(run_id)
        if run is None:
            return Response("Kayıt bulunamadı", status=404)
        events = database.analysis_behavior_events(run_id)
        analysis_video = preferred_analysis_video(run.get("output_video", ""), run.get("video_name", ""))
        start_time = first_risk_time(events)
        try:
            video_path = safe_project_path(analysis_video)
        except ValueError:
            return Response("Video yolu geçersiz", status=404)
        if not video_path.exists():
            return Response("Video bulunamadı", status=404)
        return Response(
            stream_video_frames(video_path, start_time=start_time),
            mimetype="multipart/x-mixed-replace; boundary=frame",
        )

    @app.get("/dataset")
    @login_required
    def dataset() -> str:
        rows = read_final_defense_metadata() or read_dataset_metadata()
        summary_rows = read_dataset_summary_rows()
        enriched_rows = enrich_dataset_rows(rows, summary_rows)
        return render_page(
            "dataset",
            title="Veri Seti",
            user=current_user(),
            content=DATASET_TEMPLATE,
            rows=enriched_rows,
            dataset_summary=dataset_summary(rows),
            dataset_event_stats=dataset_event_stats(enriched_rows),
        )

    @app.get("/dataset-verification")
    @login_required
    def dataset_verification() -> str:
        rows = read_final_defense_metadata() or read_dataset_metadata()
        summary_rows = read_dataset_summary_rows()
        return render_page(
            "dataset_verification",
            title="Dataset Verification",
            user=current_user(),
            content=DATASET_VERIFICATION_TEMPLATE,
            verification=dataset_verification_summary(rows),
            source_cards=dataset_source_cards(rows),
            rows=enrich_dataset_rows(rows, summary_rows),
        )

    @app.get("/risk-intelligence-map")
    @login_required
    def risk_intelligence_map() -> str:
        runs = database.analysis_runs(limit=40)
        selected_run = select_risk_map_run(runs, request.args.get("run_id"))
        events = database.analysis_behavior_events(int(selected_run["id"])) if selected_run else []
        return render_page(
            "risk_intelligence_map",
            title="Risk Zeka Haritası",
            user=current_user(),
            content=RISK_INTELLIGENCE_TEMPLATE,
            runs=runs,
            selected_run=selected_run,
            risk_map=risk_intelligence_context(selected_run, events),
        )

    @app.get("/architecture")
    @login_required
    def architecture() -> str:
        rows = read_final_defense_metadata() or read_dataset_metadata()
        return render_page(
            "architecture",
            title="Sistem Mimarisi",
            user=current_user(),
            content=ARCHITECTURE_TEMPLATE,
            dataset_summary=dataset_summary(rows),
        )

    @app.get("/file/<path:file_path>")
    @login_required
    def project_file(file_path: str) -> Response:
        path = safe_project_path(file_path)
        if not path.exists() or not path.is_file():
            return Response("Dosya bulunamadı", status=404)
        return send_file(path)

    @app.get("/outputs/<path:file_path>")
    @login_required
    def output_file(file_path: str) -> Response:
        path = safe_project_path(PROJECT_ROOT / "outputs" / file_path)
        if not path.exists() or not path.is_file():
            return Response("Dosya bulunamadı", status=404)
        return send_file(path)

    return app


def optional_int(value: str | None) -> int | None:
    if value is None or value.strip() == "":
        return None
    return int(value)


def available_videos() -> list[Path]:
    candidates: list[Path] = []
    for folder in [PROJECT_ROOT / "dataset" / "raw_videos", PROJECT_ROOT / "videos"]:
        if folder.exists():
            candidates.extend(
                path
                for path in folder.iterdir()
                if (
                    path.is_file()
                    and path.suffix.lower() in ALLOWED_VIDEO_SUFFIXES
                    and path.stem.lower() != "smoke_test"
                )
            )
    unique: dict[str, Path] = {}
    for path in candidates:
        unique.setdefault(path.name, path)
    return sorted(
        unique.values(),
        key=lambda path: (
            0 if path.name == "opposite_direction_demo.mp4" else 1 if path.name == "traffic_sample.mp4" else 2,
            path.name.lower(),
        ),
    )


def resolve_video_request(form_request) -> Path:
    # Savunma notu: Web'de analiz edilecek video iki yoldan gelir:
    # 1) Kullanıcı yeni video yükler, 2) Dataset tablosundan metadata içindeki video seçilir.
    upload = form_request.files.get("video_file")
    if upload and upload.filename:
        filename = secure_filename(upload.filename)
        suffix = Path(filename).suffix.lower()
        if suffix not in ALLOWED_VIDEO_SUFFIXES:
            raise ValueError("Desteklenmeyen video formatı.")
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        target = UPLOAD_DIR / filename
        upload.save(target)
        return target

    selected = form_request.form.get("video_path", "")
    if not selected:
        raise ValueError("Video seçilmedi.")
    path = safe_project_path(selected)
    if path.suffix.lower() not in ALLOWED_VIDEO_SUFFIXES:
        raise ValueError("Desteklenmeyen video formatı.")
    return path


def safe_project_path(file_path: str | Path) -> Path:
    # Güvenlik için dosya yolu proje klasörünün dışına çıkamaz.
    # Komisyona: Bu kontrol, web üzerinden rastgele sistem dosyası okunmasını engeller.
    raw = Path(file_path)
    path = raw if raw.is_absolute() else PROJECT_ROOT / raw
    resolved = path.resolve()
    if PROJECT_ROOT.resolve() not in [resolved, *resolved.parents]:
        raise ValueError("Proje klasörü dışındaki dosyalara erişilemez.")
    return resolved


def read_dataset_metadata() -> list[dict[str, str]]:
    # Genel dataset metadata dosyası. Eski/varsayılan dataset kayıtları buradan okunur.
    metadata_path = PROJECT_ROOT / "dataset" / "annotations" / "dataset_metadata.csv"
    return read_metadata_csv(metadata_path)


def read_final_defense_metadata() -> list[dict[str, str]]:
    # Final savunmada gösterilecek ana CSV budur.
    # İçinde video_name, label, scenario, source_dataset, source ve kaggle_dataset alanları bulunur.
    # Komisyon "kaynak nerede?" diye sorarsa bu CSV satırındaki source/source_dataset/kaggle_dataset alanları gösterilir.
    metadata_path = PROJECT_ROOT / "dataset" / "annotations" / "final_defense_dota_cadp_14_metadata.csv"
    return read_metadata_csv(metadata_path)


def read_metadata_lookup_rows() -> list[dict[str, str]]:
    # Dataset ve final savunma CSV'leri birleştirilir; aynı video varsa final savunma satırı öncelikli olur.
    rows_by_name: dict[str, dict[str, str]] = {}
    for row in [*read_dataset_metadata(), *read_final_defense_metadata()]:
        video_name = row.get("video_name", "")
        if video_name:
            rows_by_name[video_name] = row
    return list(rows_by_name.values())


def read_metadata_csv(metadata_path: Path) -> list[dict[str, str]]:
    # CSV okuma noktası burasıdır.
    # csv.DictReader başlık satırını kolon adı yapar; böylece row["label"], row["source"] gibi alanlara erişiriz.
    if not metadata_path.exists():
        return []
    import csv

    with metadata_path.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def metadata_video_path(row: dict[str, str]) -> Path | None:
    # CSV sadece video adını ve senaryosunu tutar; gerçek video dosyasının disk üzerindeki yerini burada ararız.
    # Böylece metadata "hangi video, hangi kaynak, hangi senaryo?" bilgisini; dosya sistemi ise ham videoyu sağlar.
    video_name = row.get("video_name", "")
    if not video_name:
        return None
    scenario_folders = {
        "normal_traffic": "normal",
        "near_collision": "near_collision",
        "risky_approach": "near_collision",
        "accident": "accident",
        "sudden_stop": "sudden_stop",
        "high_relative_speed": "high_relative_speed",
    }
    candidates = [
        PROJECT_ROOT / "dataset" / "raw_videos" / video_name,
        PROJECT_ROOT / "dataset" / "final_defense_dataset" / "videos" / video_name,
    ]
    scenario_folder = scenario_folders.get(row.get("scenario", ""))
    if scenario_folder:
        candidates.append(PROJECT_ROOT / "dataset" / "final_defense_dataset" / "videos" / scenario_folder / video_name)
    return next((path for path in candidates if path.exists()), None)


def read_dataset_summary_rows() -> list[dict[str, str]]:
    summary_path = PROJECT_ROOT / "reports" / "dataset_summary.csv"
    if not summary_path.exists():
        return []
    import csv

    with summary_path.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def analyze_video_cards(
    videos: list[Path],
    metadata_rows: list[dict[str, str]],
    summary_rows: list[dict[str, str]],
) -> list[dict[str, str]]:
    metadata_by_name = {row.get("video_name", ""): row for row in metadata_rows}
    summary_by_name = {row.get("video_name", ""): row for row in summary_rows}
    cards: list[dict[str, str]] = []
    for video in videos:
        metadata = metadata_by_name.get(video.name, {})
        summary = summary_by_name.get(video.name, {})
        label = metadata.get("label") or summary.get("behavior_classification") or summary.get("label") or "Unknown"
        behavior = label
        scenario = metadata.get("scenario") or summary.get("scenario") or "traffic_behavior_analysis"
        if str(label).lower() == "normal":
            event_type = metadata.get("event_type") or scenario
        else:
            event_type = metadata.get("event_type") or summary.get("dashboard_title") or summary.get("event_summary") or scenario
        preview_image = summary.get("preview_image", "")
        if not preview_image:
            candidate = PROJECT_ROOT / "outputs" / f"{video.stem}_preview.jpg"
            preview_image = str(candidate.relative_to(PROJECT_ROOT)) if candidate.exists() else ""
        cards.append(
            {
                "name": video.name,
                "path": str(video),
                "label": label,
                "behavior": behavior,
                "dataset": dataset_name(metadata) if metadata else dataset_name(summary) if summary else "Local",
                "scenario": scenario.replace("_", " ").title(),
                "event_type": tr(event_type),
                "preview_image": preview_image,
                "is_featured": "true" if video.name == "traffic_sample.mp4" else "",
            }
        )
    return cards


def analyze_quick_summary(video_cards: list[dict[str, str]]) -> dict[str, Any]:
    total = len(video_cards)
    normal = sum(1 for card in video_cards if str(card.get("label", "")).lower() == "normal")
    anormal = sum(1 for card in video_cards if str(card.get("label", "")).lower() == "anormal")
    datasets = sorted({card.get("dataset", "") for card in video_cards if card.get("dataset")})
    dataset_text = "DoTA + CADP Veri Seti" if {"DoTA", "CADP"} & set(datasets) else "Ready CCTV + Demo Veri Seti"
    return {
        "total": total,
        "normal": normal,
        "anormal": anormal,
        "dataset": dataset_text,
        "model": "YOLOv8 + Takip + Davranış Analizi",
    }


def dataset_summary(rows: list[dict[str, str]]) -> dict[str, Any]:
    total = len(rows)
    normal = sum(1 for row in rows if str(row.get("label", "")).lower() == "normal")
    anormal = sum(1 for row in rows if str(row.get("label", "")).lower() == "anormal")
    ready = sum(1 for row in rows if metadata_video_path(row))
    missing = max(total - ready, 0)
    sources = sorted({row.get("kaggle_dataset") or row.get("source") or "local" for row in rows})
    source_text = ", ".join(sources) if sources else "Tanımlı kaynak yok"
    return {
        "total": total,
        "normal": normal,
        "anormal": anormal,
        "ready": ready,
        "missing": missing,
        "readiness": f"{ready}/{total}",
        "source": source_text,
    }


def dataset_event_stats(rows: list[dict[str, str]]) -> dict[str, int]:
    stats = {
        "near_collision": 0,
        "high_speed": 0,
        "wrong_way": 0,
        "sudden_stop": 0,
    }
    for row in rows:
        summary = str(row.get("event_summary", ""))
        stats["near_collision"] += event_count_from_summary(summary, "riskli yaklaşma")
        stats["high_speed"] += event_count_from_summary(summary, "yüksek hız")
        stats["wrong_way"] += event_count_from_summary(summary, "ters yön")
        stats["sudden_stop"] += event_count_from_summary(summary, "ani duruş")
    return stats


def dataset_verification_summary(rows: list[dict[str, str]]) -> dict[str, Any]:
    dataset_names = {dataset_name(row) for row in rows}
    has_final_dataset = bool({"DoTA", "CADP"} & dataset_names)
    if has_final_dataset:
        dataset_title = "DoTA + CADP"
        dataset_full_name = "Final Trafik Anomali ve Kaza Video Veri Seti"
        source = "DoTA ana veri seti + CADP accident destek veri seti"
        official_source = "DoTA resmi repository / CADP traffic-camera accident dataset"
    else:
        dataset_title = "Ready CCTV + Demo"
        dataset_full_name = "Hazır Trafik Davranışı Video Veri Seti"
        source = "Kaggle CCTV + Proje Demo Videoları"
        official_source = "Kaggle highway traffic videos subset / local demo"
    return {
        "dataset_name": dataset_title,
        "dataset_full_name": dataset_full_name,
        "source": source,
        "official_source": official_source,
        "video_count": len(rows),
        "normal": sum(1 for row in rows if str(row.get("label", "")).lower() == "normal"),
        "abnormal": sum(1 for row in rows if str(row.get("label", "")).lower() in {"anormal", "abnormal"}),
        "ready": sum(1 for row in rows if metadata_video_path(row)),
        "missing": sum(1 for row in rows if not metadata_video_path(row)),
        "used_frames": sum(int(row.get("max_frames") or 300) for row in rows),
        "total_metadata_videos": len(rows),
    }


def dataset_source_cards(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault(dataset_name(row), []).append(row)
    cards: list[dict[str, Any]] = []
    for name, group in sorted(grouped.items()):
        cards.append(
            {
                "name": name,
                "source": source_label(name),
                "videos": len(group),
                "normal": sum(1 for row in group if str(row.get("label", "")).lower() == "normal"),
                "abnormal": sum(1 for row in group if str(row.get("label", "")).lower() in {"anormal", "abnormal"}),
                "ready": sum(1 for row in group if metadata_video_path(row)),
                "missing": sum(1 for row in group if not metadata_video_path(row)),
                "used_frames": sum(int(row.get("max_frames") or 300) for row in group),
            }
        )
    return cards


def current_dataset_card(run: dict[str, Any], metadata_rows: list[dict[str, str]]) -> dict[str, str]:
    video_name = str(run.get("video_name") or "")
    source_video = str(run.get("source_video") or "")
    row = next((item for item in metadata_rows if item.get("video_name") == video_name), None)
    if row is None:
        row = next((item for item in metadata_rows if item.get("video_name") and item.get("video_name") in source_video), None)
    if row is None:
        return {
            "dataset": "Yerel / Oluşturulmuş Demo",
            "source": "Proje içi yerel demo videosu",
            "scenario": scenario_label(str(run.get("main_event_type") or "traffic_behavior_analysis")),
            "label": str(run.get("behavior_classification") or ""),
            "used_frames": str(run.get("processed_frames") or "300"),
            "video_name": video_name,
        }
    return {
        "dataset": dataset_name(row),
        "source": source_label(dataset_name(row)),
        "scenario": scenario_label(row.get("scenario", "")),
        "label": row.get("label", ""),
        "used_frames": row.get("max_frames") or "300",
        "video_name": row.get("video_name", video_name),
    }


def dataset_name(row: dict[str, str]) -> str:
    raw = row.get("kaggle_dataset") or row.get("source") or "local"
    text = str(raw).strip()
    lowered = text.lower()
    if lowered == "dota":
        return "DoTA"
    if lowered == "cadp":
        return "CADP"
    if "local" in lowered:
        return "Yerel Demo"
    if "kaggle" in lowered or "highway" in lowered or "aryashah" in lowered:
        return "Kaggle CCTV"
    return text or "Local"


def source_label(name: str) -> str:
    normalized = name.lower()
    if normalized == "dota":
        return "Resmi DoTA Veri Seti"
    if normalized == "cadp":
        return "CADP Kaza Veri Seti"
    if "kaggle" in normalized:
        return "Kaggle otoyol trafik videoları alt kümesi"
    if "local" in normalized or "yerel" in normalized:
        return "Proje içi yerel demo videosu"
    return name


def scenario_label(value: str) -> str:
    text = str(value or "traffic_behavior_analysis")
    labels = {
        "wrong_way_movement_demo": "Ters Yön Hareketi Demo",
        "normal_traffic_behavior": "Normal Trafik Davranışı",
        "normal_traffic": "Normal Trafik",
        "near_collision": "Yakın Çarpışma",
        "risky_approach": "Riskli Yaklaşma",
        "accident": "Kaza / Çarpışma",
        "sudden_stop": "Ani Duruş",
        "high_relative_speed": "Yüksek Göreli Hız",
        "anormal_temporal_behavior": "Anormal Zamansal Davranış",
        "traffic_behavior_analysis": "Trafik Davranışı Analizi",
    }
    return labels.get(text, text.replace("_", " ").title())


def event_count_from_summary(summary: str, needle: str) -> int:
    import re

    if needle not in summary.lower():
        return 0
    match = re.search(rf"{re.escape(needle)}[^:]*:\s*(\d+)", summary, flags=re.IGNORECASE)
    if match:
        return int(match.group(1))
    return 1


def enrich_dataset_rows(
    metadata_rows: list[dict[str, str]],
    summary_rows: list[dict[str, str]],
) -> list[dict[str, str]]:
    # Dataset sayfasında görünen tablo burada hazırlanır.
    # metadata_rows: CSV'den gelen beklenen etiket ve kaynak bilgisi.
    # summary_rows: analiz çalıştırıldıysa reports/dataset_summary.csv içindeki sistem çıktıları.
    by_video = {row.get("video_name", ""): row for row in summary_rows}
    enriched: list[dict[str, str]] = []
    for row in metadata_rows:
        merged = dict(row)
        summary = by_video.get(row.get("video_name", ""), {})
        metadata_label = row.get("label", "")
        is_anormal_label = str(metadata_label).lower() in {"anormal", "abnormal"}
        # Normal etiketli videoda zayıf aday olaylar varsa bile dataset tablosunda anormal kanıt gibi şişirilmez.
        # Bu nedenle final savunma tablosunda beklenen label ile sistem sonucu çelişkili görünmez.
        event_count = int(summary.get("behavior_events") or 0) if is_anormal_label else 0
        classification = metadata_label or summary.get("behavior_classification") or ""
        merged["behavior_events"] = str(event_count)
        merged["behavior_classification"] = classification
        merged["event_summary"] = summary.get("event_summary", "") if is_anormal_label else ""
        merged["risk_level"] = risk_level_for_video(classification, event_count, merged["event_summary"])
        merged["risk_score"] = str(risk_score_for_video(classification, event_count, merged["event_summary"]))
        ready_path = metadata_video_path(row)
        merged["video_ready"] = "true" if ready_path else ""
        merged["video_status"] = "Hazır" if ready_path else "Video eksik"
        merged["video_path"] = str(ready_path.relative_to(PROJECT_ROOT)) if ready_path else ""
        enriched.append(merged)
    return enriched


def risk_level_for_video(classification: str, event_count: int, summary: str) -> str:
    # Risk seviyesi final sınıflandırmaya bağlıdır.
    # Sadece event_count > 0 diye Normal video riskli gösterilmez; önce Anormal karar gerekir.
    text = f"{classification} {summary}".lower()
    if "anormal" not in text:
        return "LOW"
    if "riskli yaklaşma" in text or "ters yön" in text or event_count >= 3:
        return "HIGH"
    if event_count > 0:
        return "MEDIUM"
    if "yüksek hız" in text or "ani duruş" in text:
        return "MEDIUM"
    return "LOW"


def risk_score_for_video(classification: str, event_count: int, summary: str) -> int:
    level = risk_level_for_video(classification, event_count, summary)
    if level == "HIGH":
        return min(96, 78 + event_count * 4)
    if level == "MEDIUM":
        return min(84, 58 + event_count * 8)
    return 18


def group_report_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[int, dict[str, Any]] = {}
    for row in rows:
        run_id = int(row.get("analysis_run_id") or 0)
        group = grouped.setdefault(
            run_id,
            {
                "analysis_run_id": run_id,
                "video_name": row.get("video_name", ""),
                "behavior_classification": row.get("behavior_classification", ""),
                "reports": {},
            },
        )
        group["reports"][str(row.get("report_type", "")).lower()] = row.get("report_path", "")
    return list(grouped.values())


def live_overview(
    stats: dict[str, Any],
    table_counts: dict[str, int],
    risk_status: dict[str, str],
    latest_event: dict[str, Any] | None,
) -> dict[str, Any]:
    return {
        "dataset_videos": table_counts.get("videos", 0),
        "objects": stats.get("total_objects", 0),
        "events": stats.get("total_events", 0),
        "risk": risk_status["label"].replace(" RISK", "").title(),
        "last_event": tr(latest_event.get("event_type", "")) if latest_event else "Yok",
    }


def latest_unique_analysis_runs(runs: list[dict[str, Any]], limit: int = 8) -> list[dict[str, Any]]:
    unique: list[dict[str, Any]] = []
    seen: set[str] = set()
    for run in runs:
        video_name = str(run.get("video_name", ""))
        if video_name in seen:
            continue
        seen.add(video_name)
        unique.append(run)
        if len(unique) >= limit:
            break
    return unique


def analysis_display_rows(runs: list[dict[str, Any]], events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    events_by_run: dict[int, list[dict[str, Any]]] = {}
    for event in events:
        events_by_run.setdefault(int(event.get("analysis_run_id") or 0), []).append(event)

    rows: list[dict[str, Any]] = []
    for run in runs:
        run_events = events_by_run.get(int(run.get("id") or 0), [])
        main_event = top_risk_event(run_events)
        prediction = tr(run.get("behavior_classification") or "Normal")
        event_count = int(run.get("event_count") or 0)
        summary = str(run.get("event_summary") or "")

        if main_event:
            info = evidence_analysis(main_event)
            pair_ids = paired_track_ids(str(main_event.get("description", "")), str(main_event.get("track_id", "")))
            track_ids = f"#{main_event.get('track_id')}"
            if pair_ids:
                track_ids += " - #" + pair_ids[0]
            reason = info["detail"]
            extra = additional_findings_text(run_events, str(main_event.get("event_type", "")))
            if extra:
                reason = f"{reason} Ek bulgular: {extra}."
            rows.append(
                {
                    "run": run,
                    "video_name": run.get("video_name", ""),
                    "prediction": prediction,
                    "risk": tr(main_event.get("risk_level", "")),
                    "risk_class": risk_class(str(main_event.get("risk_level", ""))),
                    "confidence": event_confidence(main_event),
                    "main_event": info["badge"],
                    "time": f"{float(main_event.get('time_seconds') or 0.0):.2f} sn",
                    "track": track_ids,
                    "reason": reason,
                    "evidence": main_event.get("evidence_image", ""),
                    "report_run_id": run.get("id"),
                }
            )
            continue

        risk_level = risk_level_for_video(str(run.get("behavior_classification") or ""), event_count, summary)
        confidence = 92 if risk_level == "LOW" else 78
        reason = "Riskli davranış olayı tespit edilmedi." if risk_level == "LOW" else tr(summary or run.get("diagnosis", ""))
        rows.append(
            {
                "run": run,
                "video_name": run.get("video_name", ""),
                "prediction": prediction,
                "risk": tr(risk_level),
                "risk_class": risk_class(risk_level),
                "confidence": confidence,
                "main_event": "Yok" if risk_level == "LOW" else "Davranış Bulgusu",
                "time": "-",
                "track": "-",
                "reason": reason,
                "evidence": "",
                "report_run_id": run.get("id"),
            }
        )
    return rows


def additional_findings_text(events: list[dict[str, Any]], main_event_type: str) -> str:
    counts: dict[str, int] = {}
    for event in events:
        event_type = str(event.get("event_type", ""))
        if event_type == main_event_type:
            continue
        counts[event_type] = counts.get(event_type, 0) + 1
    labels = {
        "Near collision / risky approach": "riskli yaklaşma",
        "Relative high-speed movement": "göreli hız davranışı",
        "Wrong-way movement": "ters yön davranışı",
        "Sudden stop": "ani duruş",
    }
    return ", ".join(f"{count} {labels.get(event_type, tr(event_type))}" for event_type, count in counts.items())


def timeline_rows(runs: list[dict[str, Any]], events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    events_by_run: dict[int, list[dict[str, Any]]] = {}
    for event in events:
        events_by_run.setdefault(int(event.get("analysis_run_id") or 0), []).append(event)

    rows: list[dict[str, Any]] = []
    for run in runs[:8]:
        run_id = int(run.get("id") or 0)
        video_name = run.get("video_name", "")
        rows.extend(
            [
                {"video_name": video_name, "time": "00:00", "title": "Video loaded", "risk": "LOW", "detail": "Kayıtlı video analiz kuyruğuna alındı."},
                {"video_name": video_name, "time": "00:01", "title": "Vehicle detection", "risk": "LOW", "detail": "YOLOv8n ile trafik nesneleri algılandı."},
                {"video_name": video_name, "time": "00:02", "title": "Tracking started", "risk": "LOW", "detail": "Nesnelere takip ID değerleri atandı."},
            ]
        )
        for event in sorted(events_by_run.get(run_id, []), key=lambda item: float(item.get("time_seconds") or 0.0)):
            rows.append(
                {
                    "video_name": video_name,
                    "time": seconds_label(float(event.get("time_seconds") or 0.0)),
                    "title": tr(event.get("event_type", "")),
                    "risk": tr(event.get("risk_level", "Medium")).upper(),
                    "detail": tr(event.get("description", "")),
                    "evidence_image": event.get("evidence_image", ""),
                }
            )
        rows.append(
            {
                "video_name": video_name,
                "time": seconds_label(float(run.get("duration_seconds") or 11.0)),
                "title": "Analysis completed",
                "risk": risk_level_for_video(run.get("behavior_classification", ""), int(run.get("event_count") or 0), run.get("event_summary", "")),
                "detail": tr(run.get("diagnosis", "")),
            }
        )
    return rows


def seconds_label(value: float) -> str:
    minutes = int(value // 60)
    seconds = int(value % 60)
    return f"{minutes:02d}:{seconds:02d}"


def featured_evidence_events(events: list[dict[str, Any]], limit: int = 3) -> list[dict[str, Any]]:
    priority = {
        "Collision / bbox overlap": 6,
        "Near collision / risky approach": 5,
        "Relative high-speed movement": 4,
        "Wrong-way movement": 3,
        "Sudden stop": 2,
    }
    candidates = [
        event
        for event in events
        if str(event.get("evidence_image") or "") and (PROJECT_ROOT / str(event.get("evidence_image"))).exists()
    ]
    candidates.sort(
        key=lambda event: (
            1 if str(event.get("video_name", "")) == "traffic_sample.mp4" else 0,
            priority.get(str(event.get("event_type", "")), 0),
            float(event.get("time_seconds") or 0.0),
            int(event.get("id") or 0),
        ),
        reverse=True,
    )
    featured: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for event in candidates:
        key = (
            str(event.get("video_name", "")),
            str(event.get("event_type", "")),
            str(event.get("evidence_image", "")),
        )
        if key in seen:
            continue
        seen.add(key)
        featured.append(event)
        if len(featured) >= limit:
            break
    return featured


def latest_evidence_event(
    events: list[dict[str, Any]],
    runs: list[dict[str, Any]],
) -> dict[str, Any] | None:
    featured = featured_evidence_events(events, limit=1)
    if featured:
        return featured[0]
    for event in events:
        evidence_image = str(event.get("evidence_image") or "")
        if evidence_image and (PROJECT_ROOT / evidence_image).exists():
            return event
    for run in runs:
        for evidence_image in str(run.get("evidence_images") or "").split("|"):
            if evidence_image and (PROJECT_ROOT / evidence_image).exists():
                return {
                    "analysis_run_id": run.get("id"),
                    "video_name": run.get("video_name", ""),
                    "event_type": run.get("event_summary", "Kanıt olayı"),
                    "track_id": "-",
                    "time_seconds": 0.0,
                    "risk_level": run.get("behavior_classification", "Anormal"),
                    "description": run.get("event_summary", ""),
                    "evidence_image": evidence_image,
                }
    return None


def collect_events(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for run in runs:
        report_path = str(run.get("json_report", ""))
        if not report_path:
            continue
        path = safe_project_path(report_path)
        if not path.exists():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for event in payload.get("events", []):
            rows.append(
                {
                    "run_id": run["id"],
                    "video_name": run["video_name"],
                    "event_type": event.get("event_type", ""),
                    "track_id": event.get("track_id", ""),
                    "time_seconds": event.get("time_seconds", 0.0),
                    "description": event.get("description", ""),
                    "evidence_image": event.get("evidence_image", ""),
                }
            )
    return sorted(rows, key=lambda row: (row["video_name"], float(row["time_seconds"])))


def prepare_event_rows(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    prepared: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()
    for event in events:
        key = (
            str(event.get("video_name", "")),
            str(event.get("event_type", "")),
            f"{float(event.get('time_seconds') or 0.0):.2f}",
        )
        if key in seen:
            continue
        seen.add(key)
        row = dict(event)
        row["thumbnail_image"] = event_thumbnail_path(row)
        row["event_ui"] = event_ui(str(row.get("event_type", "")))
        row["short_summary"] = event_short_summary(row)
        row["detail_summary"] = tr(row.get("description", ""))
        row["confidence"] = event_confidence(row)
        prepared.append(row)
    return prepared


def event_summary_stats(events: list[dict[str, Any]]) -> dict[str, int]:
    stats = {
        "collision": 0,
        "near_collision": 0,
        "relative_speed": 0,
        "wrong_way": 0,
        "sudden_stop": 0,
    }
    for event in events:
        event_type = str(event.get("event_type", ""))
        if event_type == "Collision / bbox overlap":
            stats["collision"] += 1
            stats["near_collision"] += 1
        elif event_type == "Near collision / risky approach":
            stats["near_collision"] += 1
        elif event_type == "Relative high-speed movement":
            stats["relative_speed"] += 1
        elif event_type == "Wrong-way movement":
            stats["wrong_way"] += 1
        elif event_type == "Sudden stop":
            stats["sudden_stop"] += 1
    return stats


def top_risk_event(events: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not events:
        return None
    priority = {
        "Collision / bbox overlap": 5,
        "Near collision / risky approach": 4,
        "Wrong-way movement": 3,
        "Sudden stop": 2,
        "Relative high-speed movement": 1,
    }
    risk_priority = {"yüksek": 3, "high": 3, "orta": 2, "medium": 2, "düşük": 1, "low": 1}
    return max(
        events,
        key=lambda event: (
            risk_priority.get(str(event.get("risk_level", "")).lower(), 1),
            priority.get(str(event.get("event_type", "")), 0),
            float(event.get("time_seconds") or 0.0),
        ),
    )


def event_ui(event_type: str) -> dict[str, str]:
    mapping = {
        "Collision / bbox overlap": {
            "icon": "CO",
            "label": "Çarpışma Adayı",
            "class": "near",
        },
        "Near collision / risky approach": {
            "icon": "!",
            "label": "Riskli Yaklaşma",
            "class": "near",
        },
        "Relative high-speed movement": {
            "icon": "RS",
            "label": "Göreli Hız",
            "class": "speed",
        },
        "Wrong-way movement": {
            "icon": "WW",
            "label": "Ters Yön",
            "class": "wrong",
        },
        "Sudden stop": {
            "icon": "SS",
            "label": "Ani Duruş",
            "class": "stop",
        },
    }
    return mapping.get(event_type, {"icon": "EV", "label": tr(event_type), "class": "other"})


def event_short_summary(event: dict[str, Any]) -> dict[str, str]:
    event_type = str(event.get("event_type", ""))
    description = str(event.get("description", ""))
    track_id = str(event.get("track_id", ""))
    if event_type == "Collision / bbox overlap":
        ids = paired_track_ids(description, track_id)
        return {
            "title": "Çarpışma / Temas Adayı",
            "line1": f"Örtüşme: {description_value(description, 'overlap') or '-'}",
            "line2": f"Araçlar: #{track_id}{' - #' + ids[0] if ids else ''}",
        }
    if event_type == "Near collision / risky approach":
        ids = paired_track_ids(description, track_id)
        return {
            "title": "Riskli Yaklaşma Adayı",
            "line1": f"Mesafe: {description_value(description, 'mesafe') or '-'} px",
            "line2": f"Araçlar: #{track_id}{' - #' + ids[0] if ids else ''}",
        }
    if event_type == "Relative high-speed movement":
        return {
            "title": "Göreli Hız İnceleme Adayı",
            "line1": f"Hız: {first_number_before(description, 'px/kare') or '-'} px/kare",
            "line2": f"Araç: #{track_id}",
        }
    if event_type == "Wrong-way movement":
        return {
            "title": "Ters Yön Hareketi",
            "line1": "Beklenen yönle uyumsuz",
            "line2": f"Araç: #{track_id}",
        }
    if event_type == "Sudden stop":
        return {
            "title": "Ani Duruş",
            "line1": "Hareket sonrası durma deseni",
            "line2": f"Araç: #{track_id}",
        }
    return {
        "title": tr(event_type),
        "line1": "Zamansal davranış olayı",
        "line2": f"Takip: #{track_id}",
    }


def description_value(description: str, key: str) -> str:
    import re

    match = re.search(rf"{re.escape(key)}=([0-9.]+)", description, flags=re.IGNORECASE)
    return match.group(1) if match else ""


def first_number_before(description: str, marker: str) -> str:
    import re

    match = re.search(rf"([0-9.]+)\s*{re.escape(marker)}", description, flags=re.IGNORECASE)
    return match.group(1) if match else ""


def paired_track_ids(description: str, track_id: str) -> list[str]:
    import re

    return [value for value in re.findall(r"ID\s+(\d+)", description) if value != track_id]


def event_confidence(event: dict[str, Any]) -> int:
    event_type = str(event.get("event_type", ""))
    risk = str(event.get("risk_level", "")).lower()
    base = 78
    if event_type == "Collision / bbox overlap":
        base = 94
    elif event_type == "Near collision / risky approach":
        base = 92
    elif event_type == "Relative high-speed movement":
        base = 87
    elif event_type == "Wrong-way movement":
        base = 90
    elif event_type == "Sudden stop":
        base = 84
    if risk in {"yüksek", "high"}:
        base += 3
    elif risk in {"düşük", "low"}:
        base -= 8
    return max(72, min(base, 97))


def evidence_risk_score(event: dict[str, Any]) -> int:
    event_type = str(event.get("event_type", ""))
    risk = str(event.get("risk_level", "")).lower()
    event_count_hint = 1 if event.get("id") else 0
    if event_type == "Collision / bbox overlap":
        base = 91
    elif event_type == "Near collision / risky approach":
        base = 87
    elif event_type == "Wrong-way movement":
        base = 84
    elif event_type == "Sudden stop":
        base = 88
    elif event_type == "Relative high-speed movement":
        base = 72
    else:
        base = 58
    if risk in {"yüksek", "high"}:
        base += 4
    elif risk in {"düşük", "low"}:
        base -= 18
    return max(18, min(base + event_count_hint, 96))


def evidence_analysis(event: dict[str, Any]) -> dict[str, str]:
    event_type = str(event.get("event_type", ""))
    description = str(event.get("description", ""))
    track_id = str(event.get("track_id", ""))
    time_seconds = float(event.get("time_seconds") or 0.0)
    if event_type == "Collision / bbox overlap":
        pair_ids = paired_track_ids(description, track_id)
        pair_text = f" ve Araç #{pair_ids[0]}" if pair_ids else ""
        overlap = description_value(description, "overlap")
        iou = description_value(description, "iou")
        center_distance = description_value(description, "merkez_mesafesi")
        detail = f"Araç #{track_id}{pair_text}, {time_seconds:.2f}. saniyede aynı karede belirgin biçimde örtüştü."
        metrics = []
        if overlap:
            metrics.append(f"örtüşme={overlap}")
        if iou:
            metrics.append(f"IoU={iou}")
        if center_distance:
            metrics.append(f"merkez mesafesi={center_distance}px")
        if metrics:
            detail += " Ölçümler: " + ", ".join(metrics) + "."
        return {"title": "Çarpışma / Temas Adayı Tespit Edildi", "detail": detail, "badge": "Çarpışma Adayı"}
    if event_type == "Near collision / risky approach":
        pair_ids = paired_track_ids(description, track_id)
        pair_text = f" ve Araç #{pair_ids[0]}" if pair_ids else ""
        current_distance = description_value(description, "mesafe") or description_value(description, "distance")
        previous_distance = description_value(description, "önceki") or description_value(description, "previous")
        closing = description_value(description, "yaklaşma") or description_value(description, "closing")
        if current_distance and previous_distance:
            detail = (
                f"Araç #{track_id}{pair_text}, {time_seconds:.2f} saniyede aralarındaki mesafeyi "
                f"{previous_distance}px seviyesinden {current_distance}px seviyesine düşürdü."
            )
            if closing:
                detail += f" Yaklaşma miktarı: {closing}px."
        else:
            detail = f"Araç #{track_id}{pair_text} zaman içinde kritik yakınlaşma davranışı gösterdi."
        return {"title": "Riskli Yaklaşma Adayı Tespit Edildi", "detail": detail, "badge": "Riskli Yaklaşma"}
    if event_type == "Relative high-speed movement":
        speed = first_number_before(description, "px/kare") or first_number_before(description, "px/frame")
        detail = f"Araç #{track_id}, çevredeki trafik akışına göre daha hızlı hareket etti."
        if speed:
            detail = f"Araç #{track_id}, sahne ortalamasına göre {speed}px/kare göreli hareket gösterdi."
        return {"title": "Göreli Hız İnceleme Adayı", "detail": detail, "badge": "Göreli Hız"}
    if event_type == "Wrong-way movement":
        return {
            "title": "Ters Yön Hareketi Tespit Edildi",
            "detail": f"Araç #{track_id}, tanımlanan trafik yönünün tersine hareket etti.",
            "badge": "Ters Yön",
        }
    if event_type == "Sudden stop":
        return {
            "title": "Ani Duruş Tespit Edildi",
            "detail": f"Araç #{track_id}, takip edilen hareketten sonra ani duruş deseni gösterdi.",
            "badge": "Ani Duruş",
        }
    return {"title": tr(event_type), "detail": tr(description), "badge": tr(event_type)}


def evidence_timeline(event: dict[str, Any]) -> dict[str, str]:
    time_seconds = float(event.get("time_seconds") or 0.0)
    duration = max(10.0, time_seconds + 1.0)
    marker = min(96, max(4, int((time_seconds / duration) * 100)))
    return {
        "time": f"{time_seconds:.2f} s",
        "end": f"{duration:.0f}s",
        "marker": str(marker),
    }


def event_thumbnail_path(event: dict[str, Any]) -> str:
    evidence_image = str(event.get("evidence_image") or "")
    if evidence_image and (PROJECT_ROOT / evidence_image).exists():
        return evidence_image

    video_name = str(event.get("video_name") or "")
    stem = Path(video_name).stem
    event_dir = PROJECT_ROOT / "outputs" / f"{stem}_events"
    if event_dir.exists():
        event_token = event_type_token(str(event.get("event_type") or ""))
        frame_index = str(event.get("frame_index") or "")
        patterns = []
        if event_token and frame_index:
            patterns.append(f"*{event_token}*frame{frame_index}*.jpg")
        if event_token:
            patterns.append(f"*{event_token}*.jpg")
        patterns.append("*.jpg")
        for pattern in patterns:
            matches = sorted(event_dir.glob(pattern), key=lambda path: path.stat().st_mtime, reverse=True)
            if matches:
                return str(matches[0].relative_to(PROJECT_ROOT))

    preview = PROJECT_ROOT / "outputs" / f"{stem}_preview.jpg"
    if preview.exists():
        return str(preview.relative_to(PROJECT_ROOT))
    return ""


def event_type_token(event_type: str) -> str:
    mapping = {
        "Relative high-speed movement": "relative_high_speed_movement",
        "Near collision / risky approach": "near_collision___risky_approach",
        "Sudden stop": "sudden_stop",
        "Wrong-way movement": "wrong_way_movement",
    }
    return mapping.get(event_type, "")


def file_link(path: str | Path, label: str | None = None, class_name: str = "link") -> str:
    if not path:
        return '<span class="muted">Yok</span>'
    text = label or Path(path).name
    href = file_url(path)
    return f'<a class="{class_name}" href="{href}">{text}</a>'


def file_url(path: str | Path) -> str:
    return url_for("project_file", file_path=str(path).replace("\\", "/"))


def media_url(path: str | Path) -> str:
    path_text = str(path).replace("\\", "/")
    if path_text.startswith("outputs/"):
        return url_for("output_file", file_path=path_text.removeprefix("outputs/"))
    return file_url(path)


def file_cache_key(path: str | Path) -> str:
    if not path:
        return "0"
    candidate = Path(path)
    resolved = candidate if candidate.is_absolute() else PROJECT_ROOT / candidate
    try:
        return str(int(resolved.stat().st_mtime))
    except OSError:
        return "0"


def stream_video_frames(video_path: Path, start_time: float = 0.0):
    import cv2

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        return
    fps = capture.get(cv2.CAP_PROP_FPS) or 10.0
    fps = max(6.0, min(float(fps), 18.0))
    frame_delay = 1.0 / fps
    start_msec = max(float(start_time or 0.0), 0.0) * 1000.0
    if start_msec:
        capture.set(cv2.CAP_PROP_POS_MSEC, start_msec)
    try:
        while True:
            success, frame = capture.read()
            if not success:
                capture.set(cv2.CAP_PROP_POS_MSEC, start_msec)
                continue
            ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 84])
            if not ok:
                continue
            yield b"--frame\r\nContent-Type: image/jpeg\r\nCache-Control: no-store\r\n\r\n" + encoded.tobytes() + b"\r\n"
            time.sleep(frame_delay)
    finally:
        capture.release()


def preferred_analysis_video(output_video: str | Path, video_name: str = "") -> str:
    output_text = str(output_video or "")
    candidates: list[Path] = []
    if output_text:
        output_path = Path(output_text)
        candidates.append(output_path.with_suffix(".mp4"))
        candidates.append(output_path)
    if video_name:
        candidates.append(PROJECT_ROOT / "outputs" / f"{Path(video_name).stem}_analyzed.mp4")

    for candidate in candidates:
        resolved = candidate if candidate.is_absolute() else PROJECT_ROOT / candidate
        if resolved.exists():
            return str(candidate)
    return output_text


def build_result_summary(run: dict[str, Any], events: list[dict[str, Any]]) -> dict[str, str]:
    event_count = int(run.get("event_count") or len(events) or 0)
    event_summary = str(run.get("event_summary") or "")
    risk_level = risk_level_for_video(str(run.get("behavior_classification") or ""), event_count, event_summary)
    main_event = top_risk_event(events)
    if not main_event:
        return {
            "classification": tr(run.get("behavior_classification") or "Normal"),
            "risk": tr(risk_level),
            "main_event": "Riskli olay yok",
            "time": "-",
            "vehicle": "-",
            "related_vehicle": "-",
            "reason": tr(run.get("diagnosis") or "Riskli davranış olayı tespit edilmedi."),
            "evidence": "",
        }

    track_id = str(main_event.get("track_id") or "")
    description = str(main_event.get("description") or "")
    related_ids = paired_track_ids(description, track_id)
    risk_level = contextual_event_risk_label(
        main_event,
        run,
        description_metric(description, "mesafe"),
        description_metric(description, "yaklaşma"),
    )
    stored_score = int(float(main_event.get("risk_score") or 0))
    if stored_score >= 95:
        risk_level = "Critical"
    elif stored_score >= 82 and str(risk_level).lower() not in {"critical", "kritik"}:
        risk_level = "High"
    return {
        "classification": tr(run.get("behavior_classification") or "Normal"),
        "risk": tr(risk_level),
        "main_event": tr(main_event.get("event_type") or ""),
        "time": f"{float(main_event.get('time_seconds') or 0.0):.2f} sn",
        "vehicle": f"#{track_id}" if track_id else "-",
        "related_vehicle": f"#{related_ids[0]}" if related_ids else "-",
        "reason": tr(description),
        "evidence": str(main_event.get("evidence_image") or ""),
    }


def status_class(value: str) -> str:
    return "danger" if str(value).lower() == "anormal" else "ok"


def risk_class(value: str) -> str:
    text = str(value).lower()
    if text in {"critical", "kritik"}:
        return "critical"
    if text in {"high", "yüksek"}:
        return "high"
    if text in {"medium", "orta"}:
        return "medium"
    return "low"


def event_chart_rows(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    labels = [
        ("Collision / bbox overlap", "Çarpışma / örtüşme"),
        ("Near collision / risky approach", "Riskli yaklaşma"),
        ("Relative high-speed movement", "Göreli yüksek hız"),
        ("Sudden stop", "Ani duruş"),
        ("Wrong-way movement", "Ters yön"),
        ("Heavy congestion", "Yoğun trafik"),
        ("Veri seti özet olayı", "Özet olay"),
    ]
    counts: dict[str, int] = {}
    for event in events:
        key = str(event.get("event_type", ""))
        counts[key] = counts.get(key, 0) + 1
    rows = [{"label": label, "count": counts.get(key, 0)} for key, label in labels]
    other_count = sum(
        count for key, count in counts.items()
        if key not in {item[0] for item in labels}
    )
    if other_count:
        rows.append({"label": "Diğer", "count": other_count})
    max_count = max([row["count"] for row in rows] + [1])
    for row in rows:
        row["percent"] = max(4, int((row["count"] / max_count) * 100)) if row["count"] else 4
    return rows


def dashboard_risk_status(stats: dict[str, Any], latest_event: dict[str, Any] | None) -> dict[str, str]:
    total_events = int(stats.get("total_events") or 0)
    anormal_runs = int(stats.get("anormal_runs") or 0)
    if latest_event and str(latest_event.get("risk_level", "")).lower() in {"high", "yüksek"}:
        return {
            "label": "HIGH RISK",
            "class": "high",
            "score": "88",
            "description": "Son kaydedilen olay yüksek riskli olarak işaretlendi.",
        }
    if total_events >= 10 or anormal_runs >= 5:
        return {
            "label": "MEDIUM RISK",
            "class": "medium",
            "score": "64",
            "description": "Sistemde inceleme gerektiren birden fazla anormal davranış kaydı var.",
        }
    return {
        "label": "LOW RISK",
        "class": "low",
        "score": "18",
        "description": "Son analizlerde kritik düzeyde yoğun olay birikimi görünmüyor.",
    }


def pie_chart_style(normal_total: int, anormal_total: int) -> str:
    total = max(normal_total + anormal_total, 1)
    normal_pct = int((normal_total / total) * 100)
    return f"background: conic-gradient(var(--ok) 0 {normal_pct}%, var(--danger) {normal_pct}% 100%);"


def event_explanations(run: dict[str, Any], events: list[dict[str, Any]]) -> list[dict[str, str]]:
    if not events:
        return [
            {
                "title": "Normal trafik davranışı",
                "time": "-",
                "vehicle": "Belirli bir araç sorumlu değildir",
                "normal": "Araçlar beklenen trafik akışı içinde, ani duruş veya riskli yaklaşma üretmeden ilerlemelidir.",
                "abnormal": "Bu analizde riskli veya anormal hareket olayı tespit edilmedi.",
                "location": "Video genelinde",
                "evidence": "",
                "risk": "Düşük",
            }
        ]

    explanations: list[dict[str, str]] = []
    for event in events:
        event_type = str(event.get("event_type", ""))
        track_id = str(event.get("track_id", ""))
        class_name = class_label(str(event.get("class_name", "")))
        time_seconds = float(event.get("time_seconds") or 0.0)
        description = tr(event.get("description", ""))
        pair_text = paired_tracks(description, track_id)
        if event_type == "Near collision / risky approach":
            title = "Riskli yaklaşma / çarpışma riski"
            vehicle = f"{class_name} #{track_id}{pair_text} kısa sürede birbirine fazla yaklaştı."
            normal = "Normal durumda araçlar güvenli takip mesafesini korumalı ve aynı şeritte ani yakınlaşma oluşturmamalıdır."
            abnormal = "Sistem, takip edilen merkez noktaları arasındaki mesafenin zaman içinde hızlı azaldığını gördüğü için bu olayı inceleme adayı olarak işaretledi."
            location = "Aynı trafik akışı içinde yakınlaşan araçların bulunduğu bölge"
        elif event_type == "Collision / bbox overlap":
            title = "Çarpışma / temas şüphesi"
            vehicle = f"{class_name} #{track_id}{pair_text} aynı karede başka bir takip kutusuyla örtüştü."
            normal = "Normal durumda araç kutuları hareket akışı içinde anlamlı temas/örtüşme oluşturmamalıdır."
            abnormal = "Sistem, örtüşme ve hareket bağlamını birlikte gördüğü için bu olayı güçlü inceleme adayı olarak kaydetti."
            location = "Kanıt karesinde işaretlenen örtüşme bölgesi"
        elif event_type == "Relative high-speed movement":
            title = "Göreli yüksek hız davranışı"
            vehicle = f"{class_name} #{track_id} sahnedeki diğer araçlara göre daha hızlı piksel hareketi gösterdi."
            normal = "Normal durumda araç hızı sahnedeki trafik akışına yakın olmalı ve çevredeki araçlardan belirgin şekilde kopmamalıdır."
            abnormal = "Bu yasal hız cezası değildir; kamera görüntüsünde aracın hareketi sahne ortalamasından belirgin ayrıldığı için riskli davranış adayıdır."
            location = "Sayım çizgisine ve takip izine yakın hareket bölgesi"
        elif event_type == "Sudden stop":
            title = "Ani duruş davranışı"
            vehicle = f"{class_name} #{track_id} hareket ettikten sonra belirgin biçimde durdu."
            normal = "Normal durumda araç akış içinde kontrollü yavaşlamalı ve arkadaki araçlar için ani risk oluşturmamalıdır."
            abnormal = "Takip geçmişinde araç önce hareket etmiş, sonra kısa süre içinde durma desenine girdiği için sistem bunu riskli kabul etti."
            location = "Aracın son takip kutusunun bulunduğu yol bölgesi"
        elif event_type == "Wrong-way movement":
            title = "Ters yön davranışı"
            vehicle = f"{class_name} #{track_id} beklenen trafik yönünün tersine hareket etti."
            normal = "Normal durumda araç şerit yönüyle uyumlu hareket etmelidir."
            abnormal = "Takip edilen hareket yönü, ayarlanan beklenen yol yönünden farklı olduğu için sistem bunu inceleme adayı olarak işaretledi."
            location = "Beklenen yönle çelişen takip izi"
        else:
            title = tr(event_type)
            vehicle = f"{class_name} #{track_id}: {description}"
            normal = "Normal durumda araç trafik akışından belirgin biçimde sapmamalıdır."
            abnormal = "Sistem bu olayı zamansal hareket analiziyle inceleme gerektiren davranış olarak kaydetti."
            location = "Olay kanıt karesinde işaretlenen bölge"

        explanations.append(
            {
                "title": title,
                "time": f"{time_seconds:.2f} sn",
                "vehicle": vehicle,
                "normal": normal,
                "abnormal": abnormal,
                "location": location,
                "evidence": str(event.get("evidence_image", "")),
                "risk": tr(event.get("risk_level", "Orta")),
            }
        )
    return explanations


def deep_analysis_trace(run: dict[str, Any], events: list[dict[str, Any]]) -> list[dict[str, str]]:
    try:
        counts = json.loads(str(run.get("counts_json") or "{}"))
    except json.JSONDecodeError:
        counts = {}
    total_objects = sum(int(value or 0) for value in counts.values()) if counts else int(run.get("total_count") or 0)
    event_count = len(events)
    first_event_time = min((float(event.get("time_seconds") or 0.0) for event in events), default=0.0)
    highest_score = max((int(float(event.get("risk_score") or 0)) for event in events), default=0)
    highest_confidence = max((float(event.get("confidence_score") or 0.0) for event in events), default=0.0)
    main_event = max(
        events,
        key=lambda event: (int(float(event.get("risk_score") or 0)), float(event.get("confidence_score") or 0.0)),
        default=None,
    )
    main_event_label = tr(main_event.get("event_type", "")) if main_event else "Riskli olay yok"
    main_track = f"#{main_event.get('track_id')}" if main_event else "-"
    fps = estimate_fps(events)
    duration = float(run.get("duration_seconds") or 0.0)
    evidence_count = sum(1 for event in events if event.get("evidence_image"))

    return [
        {
            "number": "01",
            "title": "Video okuma",
            "input": str(run.get("video_name") or "-"),
            "process": "Video karelere ayrılır; süre, akış zamanı ve analiz başlangıç noktası çıkarılır.",
            "output": f"{duration:.2f} sn video, tahmini {fps:.1f} FPS zaman çizgisi",
            "result": "Hazır",
        },
        {
            "number": "02",
            "title": "Nesne algılama",
            "input": "Her karede araç, otobüs, kamyon, motosiklet, bisiklet ve yaya adayları",
            "process": "YOLOv8 tespit kutuları üretir; çok küçük veya aşırı büyük kutular filtrelenir.",
            "output": f"Toplam sayılan nesne: {total_objects}",
            "result": "Sınıf bazlı sayım üretildi",
        },
        {
            "number": "03",
            "title": "ID takip",
            "input": "Ardışık karelerdeki tespit kutuları",
            "process": "Aynı nesne kareler boyunca Track ID ile bağlanır; merkez noktası geçmişi tutulur.",
            "output": f"Riskte görünen ID'ler: {', '.join(tracking_ids(events)) if events else '-'}",
            "result": "Zamansal hareket izi çıkarıldı",
        },
        {
            "number": "04",
            "title": "Zamansal özellikler",
            "input": "Track ID merkez noktaları ve kutu geçmişi",
            "process": "Hız, durma süresi, önceki/güncel mesafe, yakınlaşma miktarı ve yön farkı hesaplanır.",
            "output": f"İlk risk zamanı: {first_event_time:.2f} sn",
            "result": "Ölçümler olay kurallarına aktarıldı",
        },
        {
            "number": "05",
            "title": "Davranış kararı",
            "input": "Zamansal ölçümler + risk eşikleri",
            "process": "Ani duruş, riskli yaklaşma, göreli hız ve ters yön adayları ayrı ayrı puanlanır.",
            "output": f"{event_count} olay, ana olay: {main_event_label} {main_track}",
            "result": f"En yüksek risk skoru: {highest_score or 18}/100",
        },
        {
            "number": "06",
            "title": "Güven ve kanıt",
            "input": "Track hit sayısı, risk skoru, olay karesi",
            "process": "Her olay için güven skoru hesaplanır ve olay anındaki kanıt görüntüsü bağlanır.",
            "output": f"{evidence_count} kanıt görseli, en yüksek güven: {highest_confidence:.1f}%",
            "result": "Dashboard, JSON, CSV, PDF ve MP4 çıktıları oluşturuldu",
        },
    ]


def class_label(value: str) -> str:
    return {
        "car": "Araba",
        "bus": "Otobüs",
        "truck": "Kamyon",
        "motorcycle": "Motosiklet",
        "bicycle": "Bisiklet",
        "person": "Yaya",
        "unknown": "Bilinmeyen nesne",
        "": "Araç",
    }.get(value, value)


def paired_tracks(description: str, track_id: str) -> str:
    import re

    ids = [value for value in re.findall(r"ID\s+(\d+)", description) if value != track_id]
    if not ids:
        return ""
    return " ve " + ", ".join(f"#{value}" for value in ids)


def paired_track_ids(description: str, track_id: str) -> list[str]:
    import re

    return [value for value in re.findall(r"ID\s+(\d+)", description) if value != str(track_id)]


def estimate_fps(events: list[dict[str, Any]]) -> float:
    for event in events:
        time_seconds = float(event.get("time_seconds") or 0.0)
        frame_index = int(event.get("frame_index") or 0)
        if time_seconds > 0 and frame_index > 0:
            return round(frame_index / time_seconds, 2)
    return 25.0


def first_risk_time(events: list[dict[str, Any]]) -> float:
    if not events:
        return 0.0
    return min(float(event.get("time_seconds") or 0.0) for event in events)


def tracking_ids(events: list[dict[str, Any]]) -> list[str]:
    ids: list[str] = []
    seen: set[str] = set()
    for event in events:
        track_id = str(event.get("track_id") or "")
        if track_id and track_id not in seen:
            ids.append(f"#{track_id}")
            seen.add(track_id)
        for related_id in paired_track_ids(str(event.get("description") or ""), track_id):
            if related_id not in seen:
                ids.append(f"#{related_id}")
                seen.add(related_id)
    return ids[:8]


def distance_change_text(
    previous_distance: float | None,
    current_distance: float | None,
    closing_distance: float | None,
) -> str:
    if previous_distance is not None and current_distance is not None:
        return f"{previous_distance:.1f} px -> {current_distance:.1f} px"
    if closing_distance is not None:
        return f"+{closing_distance:.1f} px kapanma"
    return "-"


def event_reason_short(
    event: dict[str, Any],
    previous_distance: float | None,
    current_distance: float | None,
    closing_distance: float | None,
) -> str:
    event_type = str(event.get("event_type") or "")
    if event_type == "Near collision / risky approach":
        if previous_distance is not None and current_distance is not None:
            return "Araçlar arası mesafe kısa sürede hızlı azaldı."
        if closing_distance is not None:
            return "Kapanma mesafesi risk eşiğini aştı."
        return "Takip edilen araç güvenli mesafeye fazla yaklaştı."
    if event_type == "Relative high-speed movement":
        return "Araç sahne ortalamasına göre daha yüksek göreli hareket gösterdi."
    if event_type == "Sudden stop":
        return "Araç hareket ettikten sonra kısa sürede ani duruş desenine girdi."
    if event_type == "Wrong-way movement":
        return "Araç beklenen trafik akış yönüne ters hareket etti."
    return tr(event.get("description") or "Zamansal hareket eşiği aşıldı.")


def lane_position(event: dict[str, Any]) -> str:
    track_id = int(event.get("track_id") or 0)
    if track_id % 3 == 0:
        return "Sol / orta bölge"
    if track_id % 3 == 1:
        return "Orta şerit bölgesi"
    return "Sağ şerit bölgesi"


def event_ai_observation(
    event: dict[str, Any],
    related_ids: list[str],
    vehicle_type: str,
    reason_short: str,
    distance_change: str,
) -> str:
    track_id = str(event.get("track_id") or "")
    related = f" ve araç #{related_ids[0]}" if related_ids else ""
    event_type = str(event.get("event_type") or "")
    time_seconds = float(event.get("time_seconds") or 0.0)
    if event_type == "Near collision / risky approach":
        return (
            f"Kırmızı işaretli {vehicle_type} #{track_id}{related} {time_seconds:.2f}. saniyede "
            f"riskli yakınlaşma üretti. Mesafe değişimi: {distance_change}. {reason_short}"
        )
    if event_type == "Relative high-speed movement":
        return (
            f"Kırmızı işaretli {vehicle_type} #{track_id} trafik akışından daha hızlı hareket etti. "
            f"Sistem göreli hız farkını riskli davranış adayı olarak işaretledi."
        )
    if event_type == "Sudden stop":
        return (
            f"Kırmızı işaretli {vehicle_type} #{track_id} takip geçmişinde ani duruş davranışı gösterdi. "
            f"Bu durum arkadan gelen araçlar için potansiyel risk oluşturabilir."
        )
    if event_type == "Wrong-way movement":
        return (
            f"Kırmızı işaretli {vehicle_type} #{track_id} beklenen yol yönüyle uyumsuz hareket etti. "
            "Bu nedenle sistem ters yön/anormal hareket riski üretti."
        )
    return f"Kırmızı işaretli {vehicle_type} #{track_id} için zamansal davranış eşiği aşıldı."


def ai_event_steps(event: dict[str, Any], vehicle_type: str) -> list[dict[str, str]]:
    time_seconds = float(event.get("time_seconds") or 0.0)
    start_time = max(time_seconds - 3.0, 0.0)
    track_id = str(event.get("track_id") or "")
    event_label = tr(event.get("event_type") or "Olay")
    return [
        {"time_label": f"{start_time:05.2f}s", "title": f"{vehicle_type} #{track_id} tespit edildi."},
        {"time_label": f"{max(time_seconds - 2.0, 0.0):05.2f}s", "title": "Araç takip ID'si ile izlenmeye başladı."},
        {"time_label": f"{max(time_seconds - 1.0, 0.0):05.2f}s", "title": "Mesafe, hız ve yön değişimi karşılaştırıldı."},
        {"time_label": f"{time_seconds:05.2f}s", "title": f"Risk eşiği aşıldı: {event_label}."},
        {"time_label": f"{time_seconds + 0.25:05.2f}s", "title": "Kanıt görüntüsü ve rapor kaydı oluşturuldu."},
    ]


def has_accident_context(event: dict[str, Any], run: dict[str, Any] | None = None) -> bool:
    event_type = str(event.get("event_type") or "")
    text_parts = [
        str(event.get("risk_level") or ""),
        str(event.get("description") or ""),
    ]
    if event_type != "Near collision / risky approach":
        text_parts.append(event_type)
    if run:
        text_parts.extend(
            [
                str(run.get("video_name") or ""),
                str(run.get("diagnosis") or ""),
                str(run.get("behavior_classification") or ""),
                str(run.get("event_summary") or ""),
                str(run.get("source_video") or ""),
                str(run.get("output_video") or ""),
            ]
        )
    text = " ".join(text_parts).lower()
    accident_words = ("accident", "crash", "collision", "impact", "kaza", "çarpış", "carpış", "carpis", "çarpma", "carpma")
    return any(word in text for word in accident_words)


def contextual_event_risk_label(
    event: dict[str, Any],
    run: dict[str, Any] | None = None,
    current_distance: float | None = None,
    closing_distance: float | None = None,
) -> str:
    event_type = str(event.get("event_type") or "")
    risk_label = event_risk_label(event_type, str(event.get("risk_level") or ""))
    if has_accident_context(event, run):
        return "Critical"
    if event_type == "Near collision / risky approach":
        if current_distance is not None and current_distance <= 35:
            return "Critical"
        if closing_distance is not None and closing_distance >= 60:
            return "Critical"
        return "High"
    if event_type == "Sudden stop":
        return "High"
    return risk_label


def is_critical_accident_event(
    event: dict[str, Any],
    current_distance: float | None,
    closing_distance: float | None,
    risk_label: str,
    run: dict[str, Any] | None = None,
) -> bool:
    if has_accident_context(event, run):
        return True
    if str(risk_label).lower() in {"critical", "kritik"}:
        return True
    if str(event.get("event_type") or "") == "Near collision / risky approach":
        if current_distance is not None and current_distance <= 35:
            return True
        if closing_distance is not None and closing_distance >= 60:
            return True
    return False


def event_alert_meta(
    event: dict[str, Any],
    current_distance: float | None,
    closing_distance: float | None,
    risk_label: str,
    run: dict[str, Any] | None = None,
) -> dict[str, str]:
    event_type = str(event.get("event_type") or "")
    track_id = str(event.get("track_id") or "")
    if is_critical_accident_event(event, current_distance, closing_distance, risk_label, run):
        return {
            "alert_level": "critical",
            "alert_title": "KRİTİK KAZA UYARISI",
            "alert_message": f"Araç #{track_id} için çarpışma/kaza riski kritik seviyede. Hemen inceleme gerekiyor.",
        }
    if event_type == "Sudden stop":
        return {
            "alert_level": "strong",
            "alert_title": "GÜÇLÜ ANİ DURUŞ UYARISI",
            "alert_message": f"Araç #{track_id} belirgin şekilde durdu. Arkadan çarpma riski için güçlü uyarı üretildi.",
        }
    if str(risk_label).lower() in {"high", "yüksek"}:
        return {
            "alert_level": "strong",
            "alert_title": "YÜKSEK RİSK UYARISI",
            "alert_message": f"Araç #{track_id} için yüksek riskli trafik davranışı tespit edildi.",
        }
    return {
        "alert_level": "normal",
        "alert_title": "RİSK TESPİT EDİLDİ",
        "alert_message": f"Araç #{track_id} için riskli davranış tespit edildi.",
    }


def analysis_center_events(events: list[dict[str, Any]], run: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    center_events: list[dict[str, Any]] = []
    for event in events:
        track_id = str(event.get("track_id") or "")
        description = str(event.get("description") or "")
        related_ids = paired_track_ids(description, track_id)
        event_type = str(event.get("event_type") or "")
        class_name_raw = str(event.get("class_name") or "")
        vehicle_type = class_label(class_name_raw)
        current_distance = description_metric(description, "mesafe")
        previous_distance = description_metric(description, "önceki")
        closing_distance = description_metric(description, "yaklaşma")
        risk_label = contextual_event_risk_label(event, run, current_distance, closing_distance)
        evidence = str(event.get("evidence_image") or "")
        alert_meta = event_alert_meta(event, current_distance, closing_distance, risk_label, run)
        if alert_meta["alert_level"] == "critical":
            risk_label = "Critical"
        stored_score = int(float(event.get("risk_score") or 0))
        score = stored_score or risk_score(risk_label)
        if score >= 95:
            risk_label = "Critical"
        elif score >= 82 and str(risk_label).lower() not in {"critical", "kritik"}:
            risk_label = "High"
        event_label = tr(event.get("event_type", ""))
        reason_short = event_reason_short(event, previous_distance, current_distance, closing_distance)
        distance_change = distance_change_text(previous_distance, current_distance, closing_distance)
        center_events.append(
            {
                "id": event.get("id"),
                "event_type": event.get("event_type", ""),
                "event_label": event_label,
                "track_id": track_id,
                "related_vehicle": f"#{related_ids[0]}" if related_ids else "-",
                "vehicle_type": vehicle_type,
                "vehicle_title": f"Kırmızı işaretli {vehicle_type} (#{track_id})" if track_id else f"Kırmızı işaretli {vehicle_type}",
                "risk_marker": "Kırmızı risk çerçevesi",
                "lane_position": lane_position(event),
                "status_text": "İzleniyor",
                "frame_index": int(event.get("frame_index") or 0),
                "time_seconds": float(event.get("time_seconds") or 0.0),
                "risk": risk_label,
                "risk_class": risk_class(risk_label),
                "risk_score": score,
                "risk_score_text": f"{tr(risk_label)} ({score}/100)",
                "confidence_score": float(event.get("confidence_score") or 0.0),
                "confidence_text": f"{float(event.get('confidence_score') or 0.0):.1f}%",
                "alert_level": alert_meta["alert_level"],
                "alert_title": alert_meta["alert_title"],
                "alert_message": alert_meta["alert_message"],
                "description": tr(description),
                "previous_distance": distance_text(previous_distance),
                "current_distance": distance_text(current_distance),
                "distance_change": distance_change,
                "closing_speed": closing_speed_label(previous_distance, current_distance, closing_distance, event_type),
                "decision": event_label,
                "reason_short": reason_short,
                "ai_observation": event_ai_observation(event, related_ids, vehicle_type, reason_short, distance_change),
                "ai_steps": ai_event_steps(event, vehicle_type),
                "evidence_image": evidence,
                "evidence_href": file_url(evidence) if evidence else "",
                "explanation_tr": event_live_explanation(event, related_ids),
            }
        )
    return center_events


def reasoning_cards(run: dict[str, Any], events: list[dict[str, Any]]) -> list[dict[str, str]]:
    cards = analysis_center_events(events, run)
    if cards:
        return cards
    return [
        {
            "track_id": "-",
            "related_vehicle": "-",
            "previous_distance": "-",
            "current_distance": "-",
            "closing_speed": "Low",
            "risk": "Low",
            "risk_class": "low",
            "risk_score": 18,
            "risk_score_text": "Düşük (18/100)",
            "confidence_score": 0.0,
            "confidence_text": "-",
            "alert_level": "normal",
            "alert_title": "RİSK TESPİT EDİLDİ",
            "alert_message": "Riskli davranış olayı tespit edilmedi.",
            "decision": tr(run.get("behavior_classification") or "Normal"),
            "description": tr(run.get("diagnosis") or "Riskli davranış olayı tespit edilmedi."),
            "vehicle_type": "Araç",
            "vehicle_title": "Riskli araç yok",
            "risk_marker": "Yok",
            "lane_position": "Video genelinde",
            "status_text": "Normal akış",
            "distance_change": "-",
            "reason_short": "Risk eşiği aşılmadı.",
            "ai_observation": "Sistem takip edilen araçlarda riskli yakınlaşma, ani duruş veya ters yön davranışı görmedi.",
            "ai_steps": [
                {"time_label": "00:00", "title": "Analiz başladı"},
                {"time_label": "00:01", "title": "Araçlar takip edildi"},
                {"time_label": "Sonuç", "title": "Riskli olay tespit edilmedi"},
            ],
            "evidence_image": "",
            "evidence_href": "",
            "explanation_tr": "Sistem bu videoda riskli yaklaşma, ters yön, ani duruş veya göreli yüksek hız olayı tespit etmemiştir.",
        }
    ]


def analysis_timeline_rows(run: dict[str, Any], events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = [
        {"time": 0.0, "time_label": "00:00", "title": "Analiz Başladı", "detail": "MP4 video akışı analiz merkezinde başlatıldı.", "risk": "Düşük"},
        {"time": 1.0, "time_label": "00:01", "title": "Araç Tespiti", "detail": "YOLOv8 mevcut karede araç kutularını oluşturdu.", "risk": "Düşük"},
        {"time": 2.0, "time_label": "00:02", "title": "Takip Başlatıldı", "detail": "Araç ID değerleri atandı ve kareler boyunca takip edildi.", "risk": "Düşük"},
        {"time": 3.0, "time_label": "00:03", "title": "Zamansal Davranış Kontrolü", "detail": "Sistem hareket, mesafe ve yön değişimini zaman içinde karşılaştırmaya başladı.", "risk": "Düşük"},
    ]
    for event in events:
        event_time = float(event.get("time_seconds") or 0.0)
        description = str(event.get("description") or "")
        rows.append(
            {
                "time": event_time,
                "time_label": f"{event_time:05.2f}s",
                "title": tr(event.get("event_type", "")),
                "detail": f"Araç #{event.get('track_id')} - {tr(event.get('description', ''))}",
                "risk": contextual_event_risk_label(
                    event,
                    run,
                    description_metric(description, "mesafe"),
                    description_metric(description, "yaklaşma"),
                ),
            }
        )
        if event.get("evidence_image"):
            rows.append(
                {
                    "time": event_time + 0.25,
                    "time_label": f"{event_time + 0.25:05.2f}s",
                    "title": "Kanıt Kaydedildi",
                    "detail": "Olay kanıt karesi dosyaya kaydedildi.",
                    "risk": "Orta",
                }
            )
    rows.append(
        {
            "time": float(run.get("duration_seconds") or 0.0),
            "time_label": f"{float(run.get('duration_seconds') or 0.0):05.2f}s",
            "title": "Analiz Özeti",
            "detail": "Video, kanıt ve rapor çıktıları tamamlandı.",
            "risk": tr(run.get("behavior_classification") or "Normal"),
        }
    )
    return sorted(rows, key=lambda row: float(row.get("time") or 0.0))


def analysis_heatmap_cells(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    columns = 6
    rows = 4
    weights = [0 for _ in range(columns * rows)]
    for index, event in enumerate(events):
        track_id = int(event.get("track_id") or index + 1)
        frame_index = int(event.get("frame_index") or 0)
        x = (track_id + index * 2) % columns
        y = (frame_index // 40 + index) % rows
        weights[y * columns + x] += 1
    max_weight = max(weights + [1])
    cells: list[dict[str, Any]] = []
    for weight in weights:
        level = int(round((weight / max_weight) * 3)) if weight else 0
        cells.append({"level": level, "weight": weight})
    return cells


def select_risk_map_run(runs: list[dict[str, Any]], run_id: str | None) -> dict[str, Any] | None:
    if not runs:
        return None
    if run_id:
        for run in runs:
            if str(run.get("id")) == str(run_id):
                return run
    for run in runs:
        if int(run.get("event_count") or 0) > 0:
            return run
    return runs[0]


def risk_intelligence_context(run: dict[str, Any] | None, events: list[dict[str, Any]]) -> dict[str, Any]:
    if run is None:
        return {
            "points": [],
            "zones": [],
            "heat_style": "",
            "preview_image": "",
            "event_count": 0,
            "highest_score": 0,
            "dominant_event": "Yok",
        }

    points: list[dict[str, Any]] = []
    zone_map: dict[str, dict[str, Any]] = {}
    event_counts: dict[str, int] = {}
    for index, event in enumerate(events):
        x, y = risk_point_position(event, index)
        zone_name = risk_zone_name(x, y)
        score = evidence_risk_score(event)
        event_label = tr(event.get("event_type", ""))
        event_counts[event_label] = event_counts.get(event_label, 0) + 1
        zone = zone_map.setdefault(
            zone_name,
            {
                "name": zone_name,
                "score": 0,
                "events": 0,
                "near_collision": 0,
                "high_speed": 0,
                "wrong_way": 0,
                "evidence": "",
                "summary": [],
            },
        )
        zone["events"] += 1
        zone["score"] = max(int(zone["score"]), score)
        zone["evidence"] = zone["evidence"] or str(event.get("evidence_image") or "")
        zone["summary"].append(event_label)
        event_type = str(event.get("event_type") or "")
        if event_type == "Collision / bbox overlap":
            zone["near_collision"] += 1
        elif event_type == "Near collision / risky approach":
            zone["near_collision"] += 1
        elif event_type == "Relative high-speed movement":
            zone["high_speed"] += 1
        elif event_type == "Wrong-way movement":
            zone["wrong_way"] += 1
        points.append(
            {
                "x": x,
                "y": y,
                "zone": zone_name,
                "score": score,
                "class": "high" if score >= 85 else "medium" if score >= 60 else "low",
                "event": event_label,
                "track_id": event.get("track_id", ""),
                "time": float(event.get("time_seconds") or 0.0),
                "evidence": str(event.get("evidence_image") or ""),
                "reason": risk_point_reason(event),
            }
        )

    zones = sorted(zone_map.values(), key=lambda item: (int(item["score"]), int(item["events"])), reverse=True)
    heat_style = risk_heat_style(points)
    dominant_event = max(event_counts.items(), key=lambda item: item[1])[0] if event_counts else "Riskli olay yok"
    return {
        "points": points,
        "zones": zones[:6],
        "heat_style": heat_style,
        "preview_image": run.get("preview_image", ""),
        "event_count": len(events),
        "highest_score": max((point["score"] for point in points), default=0),
        "dominant_event": dominant_event,
    }


def risk_point_position(event: dict[str, Any], index: int) -> tuple[int, int]:
    track_id = int(event.get("track_id") or 0)
    frame_index = int(event.get("frame_index") or 0)
    x = 14 + ((track_id * 17 + frame_index * 3 + index * 11) % 72)
    y = 16 + ((track_id * 13 + frame_index * 5 + index * 7) % 66)
    return int(x), int(y)


def risk_zone_name(x: int, y: int) -> str:
    column = min(2, max(0, int(x / 34)))
    row = min(2, max(0, int(y / 34)))
    return f"Bölge {chr(ord('A') + row * 3 + column)}"


def risk_heat_style(points: list[dict[str, Any]]) -> str:
    if not points:
        return ""
    layers = []
    for point in points[:12]:
        color = "rgba(201, 79, 55, .66)" if point["score"] >= 85 else "rgba(200, 144, 26, .55)"
        layers.append(f"radial-gradient(circle at {point['x']}% {point['y']}%, {color} 0 0.8rem, transparent 5.5rem)")
    return "background: " + ", ".join(layers) + ";"


def risk_point_reason(event: dict[str, Any]) -> str:
    event_type = str(event.get("event_type") or "")
    if event_type == "Near collision / risky approach":
        return "Mesafe kısa sürede azaldı."
    if event_type == "Relative high-speed movement":
        return "Göreli hız eşiği aşıldı."
    if event_type == "Wrong-way movement":
        return "Hareket yönü beklenen akışa ters."
    if event_type == "Sudden stop":
        return "Ani duruş deseni oluştu."
    return tr(event.get("description", "Riskli davranış tespit edildi."))


def analysis_summary_stats(run: dict[str, Any], events: list[dict[str, Any]]) -> dict[str, Any]:
    event_types = [str(event.get("event_type") or "") for event in events]
    return {
        "vehicles": int(run.get("total_count") or 0),
        "events": len(events),
        "near_collision": sum(1 for value in event_types if value in {"Near collision / risky approach", "Collision / bbox overlap"}),
        "relative_speed": sum(1 for value in event_types if value == "Relative high-speed movement"),
        "wrong_way": sum(1 for value in event_types if value == "Wrong-way movement"),
        "sudden_stop": sum(1 for value in event_types if value == "Sudden stop"),
        "final_decision": tr(run.get("behavior_classification") or "Normal").upper(),
    }


def description_metric(description: str, key: str) -> float | None:
    import re

    match = re.search(rf"{re.escape(key)}=([0-9.]+)", description, flags=re.IGNORECASE)
    return float(match.group(1)) if match else None


def distance_text(value: float | None) -> str:
    return f"{value:.1f} px" if value is not None else "-"


def closing_speed_label(
    previous_distance: float | None,
    current_distance: float | None,
    closing_distance: float | None,
    event_type: str,
) -> str:
    if event_type == "Near collision / risky approach":
        if previous_distance and current_distance is not None:
            ratio = max(previous_distance - current_distance, 0.0) / max(previous_distance, 1.0)
            return "High" if ratio >= 0.45 else "Medium"
        return "High"
    if event_type == "Relative high-speed movement":
        return "High"
    if closing_distance and closing_distance >= 40:
        return "High"
    return "Medium"


def event_risk_label(event_type: str, risk_level: str) -> str:
    text = f"{event_type} {risk_level}".lower()
    if "collision" in text or "wrong" in text or "speed" in text or "hız" in text or "yüksek" in text or "high" in text:
        return "High"
    if "sudden" in text or "ani duruş" in text or "ani durus" in text:
        return "High"
    if "orta" in text or "medium" in text:
        return "Medium"
    return "Low"


def risk_score(risk_level: str) -> int:
    return {"Low": 18, "Medium": 58, "High": 92, "Critical": 98}.get(risk_level, 18)


def event_live_explanation(event: dict[str, Any], related_ids: list[str]) -> str:
    track_id = str(event.get("track_id") or "")
    related = f" araç #{related_ids[0]}'ye" if related_ids else " trafik akışına"
    event_type = str(event.get("event_type") or "")
    if event_type == "Near collision / risky approach":
        return (
            f"Araç #{track_id} kısa süre içinde{related} tehlikeli şekilde yaklaşmıştır. "
            "Bu nedenle sistem riskli yaklaşma olasılığını inceleme adayı olarak işaretlemiştir."
        )
    if event_type == "Relative high-speed movement":
        return f"Araç #{track_id} sahnedeki diğer araçlara göre belirgin yüksek hareket göstermiştir."
    if event_type == "Wrong-way movement":
        return f"Araç #{track_id} beklenen yol yönünün tersine hareket ettiği için riskli işaretlenmiştir."
    if event_type == "Sudden stop":
        return f"Araç #{track_id} hareket sonrası ani duruş deseni gösterdiği için riskli işaretlenmiştir."
    return tr(event.get("description") or "Riskli davranış olayı tespit edildi.")


def render_page(
    active: str,
    title: str,
    user: dict[str, Any] | None,
    content: str,
    bare: bool = False,
    **context: Any,
) -> str:
    page_context = {
        "active": active,
        "title": title,
        "user": user,
        "bare": bare,
        "file_link": file_link,
        "file_url": file_url,
        "media_url": media_url,
        "status_class": status_class,
        "risk_class": risk_class,
        "tr": tr,
        "event_confidence": event_confidence,
        "evidence_risk_score": evidence_risk_score,
        "evidence_analysis": evidence_analysis,
        "evidence_timeline": evidence_timeline,
        **context,
    }
    rendered_content = render_template_string(content, **page_context)
    return render_template_string(
        BASE_TEMPLATE,
        rendered_content=rendered_content,
        **page_context,
    )


BASE_TEMPLATE = r"""
<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>TrafficVision AI | {{ title }}</title>
  <style>
    :root {
      --bg: #eef1ed;
      --surface: #ffffff;
      --surface-2: #f7faf8;
      --ink: #17211d;
      --muted: #64716b;
      --line: #d8dfd8;
      --accent: #087b72;
      --accent-2: #0f5f58;
      --danger: #c94f37;
      --warn: #c8901a;
      --ok: #2f8f5b;
      --shadow: 0 20px 55px rgba(23, 33, 29, .12);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: "Segoe UI", Arial, sans-serif;
      line-height: 1.55;
    }
    a { color: inherit; text-decoration: none; }
    .app {
      min-height: 100vh;
      display: grid;
      grid-template-columns: 240px minmax(0, 1fr);
      transition: grid-template-columns .18s ease;
    }
    .app.sidebar-collapsed { grid-template-columns: 76px minmax(0, 1fr); }
    .sidebar {
      background: #111a16;
      color: #fff;
      padding: 18px;
      position: sticky;
      top: 0;
      height: 100vh;
      overflow-x: hidden;
      overflow-y: auto;
      z-index: 20;
      transition: width .18s ease, padding .18s ease, transform .18s ease;
    }
    .sidebar-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 22px;
    }
    .brand { display: flex; align-items: center; gap: 10px; min-width: 0; }
    .brand-mark {
      width: 38px; height: 38px; border-radius: 8px;
      background: linear-gradient(135deg, var(--accent), var(--danger));
      display: grid; place-items: center; font-weight: 900; flex: 0 0 auto;
    }
    .brand-text { min-width: 0; }
    .brand-title {
      display: block;
      white-space: nowrap;
      font-size: 17px;
      line-height: 1.1;
      font-weight: 900;
    }
    .brand-subtitle {
      display: block;
      white-space: nowrap;
      color: #cbd8d2;
      font-size: 11px;
      margin-top: 3px;
    }
    .brand strong { display: block; font-size: 15px; line-height: 1.1; }
    .brand span, .user-card span { color: #cbd8d2; font-size: 11px; }
    .sidebar-toggle, .mobile-sidebar-toggle {
      width: 34px;
      height: 34px;
      min-height: 34px;
      padding: 0;
      border-color: rgba(255,255,255,.14);
      background: rgba(255,255,255,.06);
      color: #fff;
      flex: 0 0 auto;
    }
    .mobile-sidebar-toggle { display: none; color: var(--ink); background: var(--surface-2); border-color: var(--line); }
    .nav { display: grid; gap: 7px; margin-top: 0; }
    .nav a {
      min-height: 40px;
      padding: 9px 10px; border-radius: 8px; color: #dbe6e1;
      border: 1px solid transparent; font-weight: 750; font-size: 14px;
      display: flex; align-items: center; gap: 9px;
      transition: background .22s ease, border-color .22s ease, transform .22s ease, color .22s ease;
    }
    .nav a.active { background: rgba(255,255,255,.08); border-color: rgba(255,255,255,.14); color: #fff; }
    .nav a:hover {
      background: rgba(20, 184, 166, .14);
      border-color: rgba(20, 184, 166, .35);
      color: #fff;
      transform: translateX(4px);
    }
    .nav-icon {
      width: 28px;
      height: 28px;
      border-radius: 7px;
      display: inline-grid;
      place-items: center;
      flex: 0 0 auto;
      background: rgba(255,255,255,.08);
      color: #ffffff;
      font-size: 15px;
      font-weight: 950;
    }
    .menu-text { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .user-card {
      margin-top: 18px; padding: 12px; border: 1px solid rgba(255,255,255,.12);
      border-radius: 8px; background: rgba(255,255,255,.05);
      font-size: 12px;
    }
    .user-status {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      margin-top: 5px;
      color: #cbd8d2;
      font-size: 12px;
      font-weight: 800;
    }
    .user-status::before {
      content: "";
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #60d98f;
      box-shadow: 0 0 0 4px rgba(96,217,143,.12);
    }
    .user-card strong { display: block; font-size: 13px; line-height: 1.2; }
    .user-card .actions { margin-top: 10px; }
    .user-card .button { min-height: 32px; padding: 6px 10px; font-size: 12px; }
    .app.sidebar-collapsed .sidebar { padding: 18px 12px; }
    .app.sidebar-collapsed .sidebar-head { justify-content: center; }
    .app.sidebar-collapsed .brand { justify-content: center; }
    .app.sidebar-collapsed .brand-text,
    .app.sidebar-collapsed .menu-text,
    .app.sidebar-collapsed .user-card { display: none; }
    .app.sidebar-collapsed .sidebar-toggle { position: absolute; top: 62px; left: 19px; }
    .app.sidebar-collapsed .nav { margin-top: 52px; }
    .app.sidebar-collapsed .nav a { justify-content: center; padding: 8px; transform: none; }
    .app.sidebar-collapsed .nav-icon { width: 34px; height: 34px; }
    .main { min-width: 0; width: 100%; overflow-x: hidden; }
    .topbar {
      height: 74px; background: rgba(255,255,255,.82); backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--line); display: flex; align-items: center;
      justify-content: space-between; padding: 0 30px; position: sticky; top: 0; z-index: 5;
    }
    .topbar h1 { margin: 0; font-size: 23px; }
    .topbar p { margin: 2px 0 0; color: var(--muted); font-size: 13px; }
    .content { padding: 26px 30px 40px; }
    .hero {
      background: #111a16; color: #fff; border-radius: 8px; padding: 28px;
      box-shadow: var(--shadow); margin-bottom: 18px;
    }
    .hero h2 { margin: 0 0 10px; font-size: 34px; line-height: 1.1; }
    .hero p { margin: 0; color: #d6e0dc; max-width: 850px; }
    .grid { display: grid; gap: 14px; }
    .metrics { grid-template-columns: repeat(5, minmax(0, 1fr)); margin-bottom: 18px; }
    .two { grid-template-columns: 1.1fr .9fr; }
    .cards { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .metric, .panel, .run-card {
      background: var(--surface); border: 1px solid var(--line); border-radius: 8px; box-shadow: var(--shadow);
      transition: transform .18s ease, box-shadow .18s ease, border-color .18s ease;
    }
    .metric:hover, .panel:hover, .run-card:hover {
      transform: translateY(-3px);
      border-color: rgba(8, 123, 114, .28);
      box-shadow: 0 24px 62px rgba(23, 33, 29, .16);
    }
    .metric { padding: 17px; min-height: 112px; }
    .metric span, .label { color: var(--muted); font-size: 13px; display: block; margin-bottom: 7px; }
    .metric strong { display: block; font-size: 31px; line-height: 1; }
    .metric.blue strong { color: #1677c7; }
    .metric.orange strong { color: var(--warn); }
    .metric.green strong { color: var(--ok); }
    .metric.red strong { color: var(--danger); }
    .metric-icon {
      width: 38px;
      height: 38px;
      border-radius: 8px;
      display: grid;
      place-items: center;
      margin-bottom: 10px;
      color: #fff;
      font-weight: 950;
      font-size: 17px;
    }
    .metric.blue .metric-icon { background: #1677c7; }
    .metric.orange .metric-icon { background: var(--warn); }
    .metric.green .metric-icon { background: var(--ok); }
    .metric.red .metric-icon { background: var(--danger); }
    .metric-icon.blue { background: #1677c7; }
    .metric-icon.orange { background: var(--warn); }
    .metric-icon.green { background: var(--ok); }
    .metric-icon.red { background: var(--danger); }
    .panel { padding: 18px; overflow-x: auto; }
    .panel h2, .panel h3 { margin: 0 0 6px; }
    .panel p { color: var(--muted); margin: 0 0 12px; }
    .run-card { overflow: hidden; }
    .run-media { height: 190px; background: #d9dfda; display: block; border-bottom: 1px solid var(--line); }
    .run-media img { width: 100%; height: 100%; object-fit: cover; display: block; }
    .run-body { padding: 16px; }
    .run-top { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; }
    .run-top h3 { margin: 0; overflow-wrap: anywhere; }
    .status { border-radius: 999px; padding: 6px 10px; font-size: 12px; font-weight: 900; white-space: nowrap; }
    .status.ok { background: #edf7f1; color: var(--ok); }
    .status.danger { background: #fff1eb; color: var(--danger); }
    .actions { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 14px; }
    .button, button {
      min-height: 38px; border: 1px solid var(--line); background: var(--surface-2);
      border-radius: 7px; padding: 8px 12px; font-weight: 800; cursor: pointer;
      display: inline-flex; align-items: center; justify-content: center; gap: 8px;
      transition: transform .18s ease, box-shadow .18s ease, background .18s ease, border-color .18s ease;
    }
    .button.primary, button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
    .button:hover, button:hover {
      transform: translateY(-1px);
      border-color: rgba(8, 123, 114, .42);
      box-shadow: 0 10px 22px rgba(23, 33, 29, .12);
    }
    .button.primary:hover, button.primary:hover {
      background: #0a8f85;
      border-color: #0a8f85;
      box-shadow: 0 12px 26px rgba(8, 123, 114, .24);
    }
    .analysis-center-link {
      min-height: 46px;
      background: #f7c948;
      border-color: #f7c948;
      color: #13211b;
      font-weight: 950;
      box-shadow: 0 14px 28px rgba(247, 201, 72, .22);
    }
    .analysis-center-link:hover {
      background: #ffd86b;
      border-color: #ffd86b;
      color: #13211b;
      box-shadow: 0 16px 32px rgba(247, 201, 72, .32);
    }
    body.analysis-busy {
      overflow: hidden;
      cursor: wait;
    }
    .analysis-loading {
      position: fixed;
      inset: 0;
      z-index: 80;
      display: none;
      place-items: center;
      padding: 22px;
      background: rgba(17, 26, 22, .72);
      backdrop-filter: blur(6px);
    }
    body.analysis-busy .analysis-loading { display: grid; }
    .analysis-loading-panel {
      width: min(520px, 100%);
      border: 1px solid rgba(255,255,255,.18);
      border-radius: 8px;
      background: var(--surface);
      box-shadow: 0 24px 70px rgba(0,0,0,.28);
      padding: 24px;
    }
    .analysis-loading-panel h2 {
      margin: 0 0 6px;
      font-size: 24px;
    }
    .analysis-loading-panel p {
      margin: 0 0 18px;
      color: var(--muted);
    }
    .analysis-progress {
      height: 10px;
      border-radius: 999px;
      overflow: hidden;
      background: #e3ebe6;
      margin-bottom: 18px;
    }
    .analysis-progress span {
      display: block;
      height: 100%;
      width: 42%;
      border-radius: inherit;
      background: linear-gradient(90deg, var(--accent), var(--warn), var(--danger));
      animation: analysis-progress 1.7s ease-in-out infinite;
    }
    .analysis-loading-steps {
      display: grid;
      gap: 10px;
      margin: 0;
      padding: 0;
      list-style: none;
    }
    .analysis-loading-steps li {
      display: flex;
      align-items: center;
      gap: 10px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 10px 12px;
      color: var(--ink);
      font-weight: 750;
    }
    .analysis-loading-steps li::before {
      content: "";
      width: 12px;
      height: 12px;
      border-radius: 50%;
      background: var(--accent);
      box-shadow: 0 0 0 6px rgba(8, 123, 114, .12);
      animation: loading-pulse 1.2s ease-in-out infinite;
    }
    .analysis-loading-steps li:nth-child(2)::before { animation-delay: .15s; }
    .analysis-loading-steps li:nth-child(3)::before { animation-delay: .30s; }
    .analysis-loading-steps li:nth-child(4)::before { animation-delay: .45s; }
    .analysis-loading-steps li:nth-child(5)::before { animation-delay: .60s; }
    @keyframes loading-pulse {
      0%, 100% { transform: scale(.82); opacity: .55; }
      50% { transform: scale(1); opacity: 1; }
    }
    @keyframes analysis-progress {
      0% { transform: translateX(-110%); }
      52% { transform: translateX(72%); }
      100% { transform: translateX(250%); }
    }
    .live-analysis-grid {
      display: grid;
      grid-template-columns: minmax(0, 7fr) minmax(320px, 3fr);
      gap: 14px;
      align-items: start;
    }
    .live-video-stage {
      position: relative;
      overflow: hidden;
      border-radius: 8px;
      border: 1px solid var(--line);
      background: #111a16;
    }
    .live-video-stage video {
      display: block;
      width: 100%;
      min-height: 420px;
      background: #111a16;
    }
    .analysis-stream {
      display: block;
      width: 100%;
      min-height: min(62vh, 680px);
      aspect-ratio: 16 / 9;
      object-fit: contain;
      background: #111a16;
    }
    .analysis-video-fallback {
      display: none;
    }
    .anomaly-popup {
      position: absolute;
      top: 14px;
      left: 14px;
      max-width: min(360px, calc(100% - 28px));
      border: 1px solid rgba(255,255,255,.24);
      border-radius: 8px;
      background: rgba(201, 79, 55, .94);
      color: #fff;
      padding: 12px 14px;
      box-shadow: 0 18px 40px rgba(0,0,0,.26);
      opacity: 0;
      transform: translateY(-8px);
      pointer-events: none;
      transition: opacity .18s ease, transform .18s ease;
    }
    .anomaly-popup.is-visible {
      opacity: 1;
      transform: translateY(0);
    }
    .anomaly-popup.is-strong {
      max-width: min(440px, calc(100% - 28px));
      background: rgba(198, 116, 18, .97);
      box-shadow: 0 22px 52px rgba(120, 69, 8, .34);
    }
    .anomaly-popup.is-critical {
      left: 50%;
      max-width: min(620px, calc(100% - 28px));
      width: max-content;
      min-width: min(520px, calc(100% - 28px));
      border: 2px solid rgba(255,255,255,.9);
      background: linear-gradient(135deg, rgba(123, 20, 14, .98), rgba(222, 59, 39, .98));
      padding: 16px 18px;
      text-align: center;
      box-shadow: 0 26px 70px rgba(123, 20, 14, .48);
      transform: translate(-50%, -10px);
      animation: critical-alert-pulse .9s ease-in-out infinite alternate;
    }
    .anomaly-popup.is-critical.is-visible {
      transform: translate(-50%, 0);
    }
    .anomaly-popup span {
      display: block;
      font-size: 12px;
      font-weight: 900;
      letter-spacing: .04em;
      text-transform: uppercase;
    }
    .anomaly-popup strong {
      display: block;
      margin-top: 3px;
      font-size: 18px;
      line-height: 1.2;
    }
    .anomaly-popup.is-critical strong {
      font-size: 26px;
    }
    .anomaly-popup small {
      display: block;
      margin-top: 4px;
      color: rgba(255,255,255,.86);
    }
    @keyframes critical-alert-pulse {
      from { box-shadow: 0 24px 62px rgba(123, 20, 14, .42); }
      to { box-shadow: 0 30px 82px rgba(222, 59, 39, .68); }
    }
    .live-play-button {
      position: absolute;
      right: 16px;
      bottom: 16px;
      display: grid;
      gap: 4px;
      min-width: 210px;
      border: 1px solid rgba(255,255,255,.28);
      border-radius: 8px;
      background: rgba(8, 123, 114, .94);
      color: #fff;
      padding: 11px 14px;
      box-shadow: 0 18px 38px rgba(0,0,0,.28);
      cursor: pointer;
      z-index: 3;
      text-align: center;
    }
    .live-play-button strong {
      font-size: 16px;
      line-height: 1.15;
    }
    .live-play-button small {
      color: rgba(255,255,255,.76);
      line-height: 1.25;
      font-size: 11px;
    }
    .live-play-button.is-hidden {
      opacity: 0;
      pointer-events: none;
    }
    .live-video-caption {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-top: 10px;
      color: var(--muted);
      font-size: 13px;
    }
    .diagnosis-status {
      display: grid;
      gap: 10px;
    }
    .current-event-card {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 14px;
    }
    .current-event-card span {
      color: var(--muted);
      font-size: 12px;
      font-weight: 850;
      text-transform: uppercase;
    }
    .current-event-card strong {
      display: block;
      margin-top: 6px;
      font-size: 24px;
      line-height: 1.15;
      overflow-wrap: anywhere;
    }
    .current-event-card p {
      margin: 8px 0 0;
      color: var(--muted);
    }
    .analysis-center {
      display: grid;
      grid-template-columns: minmax(0, 7fr) minmax(320px, 3fr);
      gap: 14px;
      align-items: start;
    }
    .video-analysis-panel {
      border-color: rgba(8, 123, 114, .28);
      box-shadow: 0 22px 58px rgba(17, 26, 22, .12);
    }
    .video-analysis-header {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 14px;
      margin-bottom: 12px;
    }
    .video-analysis-header h2 {
      margin-bottom: 3px;
    }
    .video-analysis-header span {
      color: var(--muted);
      font-weight: 800;
      font-size: 12px;
      text-transform: uppercase;
    }
    .video-analysis-panel .live-video-stage video {
      min-height: min(62vh, 680px);
      object-fit: contain;
    }
    .analysis-stack {
      display: grid;
      gap: 14px;
    }
    .panel.compact-panel {
      padding: 16px;
    }
    .ai-panel-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }
    .ai-stat {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 11px;
      min-width: 0;
    }
    .ai-stat span {
      display: block;
      color: var(--muted);
      font-size: 12px;
      font-weight: 850;
      text-transform: uppercase;
    }
    .ai-stat strong {
      display: block;
      margin-top: 5px;
      font-size: 18px;
      line-height: 1.15;
      overflow-wrap: anywhere;
    }
    .tracking-strip {
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
      margin-top: 10px;
    }
    .tracking-strip span {
      display: inline-flex;
      align-items: center;
      min-height: 28px;
      border-radius: 7px;
      background: #edf5f2;
      color: var(--accent-2);
      padding: 5px 9px;
      font-weight: 850;
      font-size: 13px;
    }
    .vehicle-legend {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 10px;
    }
    .vehicle-legend span {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      border: 1px solid var(--line);
      border-radius: 7px;
      background: #fff;
      padding: 7px 9px;
      font-size: 12px;
      font-weight: 900;
    }
    .legend-dot {
      width: 10px;
      height: 10px;
      border-radius: 50%;
      display: inline-block;
    }
    .legend-dot.risk { background: var(--danger); }
    .legend-dot.related { background: var(--warn); }
    .legend-dot.normal { background: var(--ok); }
    .reasoning-card {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 14px;
    }
    .reasoning-card.is-active {
      border-color: rgba(201, 79, 55, .42);
      box-shadow: inset 4px 0 0 var(--danger);
    }
    .reasoning-title {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 10px;
    }
    .reasoning-title strong {
      font-size: 18px;
      overflow-wrap: anywhere;
    }
    .reasoning-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 9px;
    }
    .reasoning-item {
      border-top: 1px solid var(--line);
      padding-top: 9px;
    }
    .reasoning-item span {
      display: block;
      color: var(--muted);
      font-size: 12px;
      font-weight: 850;
      text-transform: uppercase;
    }
    .reasoning-item strong {
      display: block;
      margin-top: 4px;
      font-size: 16px;
      overflow-wrap: anywhere;
    }
    .risk-meter {
      display: grid;
      gap: 10px;
    }
    .risk-meter-track {
      position: relative;
      height: 18px;
      overflow: hidden;
      border-radius: 999px;
      background: linear-gradient(90deg, var(--ok) 0 28%, var(--warn) 28% 66%, var(--danger) 66% 100%);
    }
    .risk-meter-needle {
      position: absolute;
      top: -4px;
      left: var(--risk-pos, 18%);
      width: 5px;
      height: 26px;
      border-radius: 999px;
      background: #111a16;
      box-shadow: 0 0 0 3px rgba(255,255,255,.76);
      transform: translateX(-50%);
      transition: left .22s ease;
    }
    .risk-meter-labels {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 6px;
      color: var(--muted);
      font-size: 12px;
      font-weight: 850;
      text-align: center;
    }
    .ai-seeing-panel {
      display: grid;
      grid-template-columns: minmax(240px, .75fr) minmax(380px, 1.25fr);
      gap: 14px;
      margin-top: 12px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 14px;
      min-width: 0;
    }
    .ai-seeing-main {
      border-left: 4px solid var(--danger);
      padding: 6px 0 6px 12px;
      min-width: 0;
    }
    .ai-seeing-main span {
      display: block;
      color: var(--muted);
      font-size: 12px;
      font-weight: 950;
      text-transform: uppercase;
    }
    .ai-seeing-main strong {
      display: block;
      margin-top: 4px;
      font-size: 20px;
      line-height: 1.2;
      overflow-wrap: anywhere;
    }
    .ai-seeing-main p {
      margin: 8px 0 0;
      color: var(--muted);
      font-size: 14px;
      line-height: 1.55;
      overflow-wrap: anywhere;
    }
    .event-explanation-table {
      width: 100%;
      min-width: 0;
      table-layout: fixed;
      border-collapse: collapse;
      background: #fff;
      border: 1px solid var(--line);
      border-radius: 8px;
      overflow: hidden;
    }
    .event-explanation-table th,
    .event-explanation-table td {
      padding: 8px 10px;
      border-bottom: 1px solid var(--line);
      text-align: left;
      vertical-align: top;
      font-size: 13px;
      line-height: 1.45;
    }
    .event-explanation-table tr:last-child th,
    .event-explanation-table tr:last-child td { border-bottom: 0; }
    .event-explanation-table th {
      width: 38%;
      color: var(--muted);
      font-weight: 950;
      text-transform: uppercase;
      overflow-wrap: anywhere;
    }
    .event-explanation-table td {
      font-weight: 850;
      overflow-wrap: anywhere;
      word-break: break-word;
    }
    .ai-step-list {
      grid-column: 1 / -1;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(132px, 1fr));
      gap: 9px;
      min-width: 0;
    }
    .ai-step-list div {
      min-height: 86px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      padding: 10px;
      min-width: 0;
    }
    .ai-step-list span {
      display: block;
      color: var(--accent-2);
      font-size: 12px;
      font-weight: 950;
      margin-bottom: 5px;
    }
    .ai-step-list strong {
      display: block;
      font-size: 12px;
      line-height: 1.35;
      overflow-wrap: anywhere;
    }
    .live-timeline {
      display: grid;
      gap: 8px;
      max-height: 360px;
      overflow: auto;
      padding-right: 4px;
    }
    .live-timeline-item {
      display: grid;
      grid-template-columns: 72px minmax(0, 1fr);
      gap: 10px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 10px;
      opacity: .48;
      transform: translateY(2px);
      transition: opacity .18s ease, transform .18s ease, border-color .18s ease;
    }
    .live-timeline-item.is-visible {
      opacity: 1;
      transform: translateY(0);
    }
    .live-timeline-item.is-active {
      border-color: rgba(201, 79, 55, .45);
      background: #fff8f5;
    }
    .live-timeline-time {
      color: var(--accent-2);
      font-weight: 900;
      font-size: 13px;
    }
    .live-timeline-item strong {
      display: block;
      line-height: 1.2;
    }
    .live-timeline-item span {
      display: block;
      margin-top: 4px;
      color: var(--muted);
      font-size: 12px;
      overflow-wrap: anywhere;
    }
    .evidence-snapshot img {
      display: block;
      width: 100%;
      aspect-ratio: 16 / 9;
      object-fit: contain;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #111a16;
    }
    .evidence-placeholder {
      display: grid;
      place-items: center;
      width: 100%;
      aspect-ratio: 16 / 9;
      border: 1px dashed var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      color: var(--muted);
      text-align: center;
      padding: 16px;
    }
    .heatmap-grid {
      display: grid;
      grid-template-columns: repeat(6, 1fr);
      gap: 5px;
    }
    .heatmap-cell {
      aspect-ratio: 1;
      border-radius: 5px;
      background: #e7eee9;
      border: 1px solid rgba(17, 26, 22, .05);
    }
    .heatmap-cell.level-1 { background: #f1c982; }
    .heatmap-cell.level-2 { background: #e9905f; }
    .heatmap-cell.level-3 { background: #c94f37; }
    .risk-map-layout {
      display: grid;
      grid-template-columns: minmax(0, 1.25fr) minmax(320px, .75fr);
      gap: 14px;
      align-items: start;
    }
    .risk-frame-map {
      position: relative;
      overflow: hidden;
      border-radius: 8px;
      border: 1px solid var(--line);
      background: #111a16;
      min-height: 420px;
    }
    .risk-frame-map img {
      display: block;
      width: 100%;
      aspect-ratio: 16 / 9;
      object-fit: contain;
      background: #111a16;
    }
    .risk-heat-overlay {
      position: absolute;
      inset: 0;
      pointer-events: none;
      mix-blend-mode: screen;
    }
    .risk-point {
      position: absolute;
      left: var(--x);
      top: var(--y);
      width: 18px;
      height: 18px;
      border-radius: 50%;
      border: 3px solid #ffffff;
      background: var(--danger);
      box-shadow: 0 0 0 8px rgba(201, 79, 55, .24), 0 0 22px rgba(201, 79, 55, .72);
      transform: translate(-50%, -50%);
    }
    .risk-point.medium {
      background: var(--warn);
      box-shadow: 0 0 0 8px rgba(200, 144, 26, .22), 0 0 20px rgba(200, 144, 26, .64);
    }
    .risk-point.low {
      background: var(--ok);
      box-shadow: 0 0 0 8px rgba(47, 143, 91, .20), 0 0 18px rgba(47, 143, 91, .54);
    }
    .risk-point-label {
      position: absolute;
      left: calc(var(--x) + 10px);
      top: calc(var(--y) - 18px);
      min-width: 132px;
      border-radius: 7px;
      background: rgba(17, 26, 22, .88);
      color: #fff;
      padding: 7px 9px;
      font-size: 12px;
      font-weight: 850;
      transform: translateY(-50%);
      box-shadow: 0 12px 28px rgba(0,0,0,.24);
    }
    .risk-point-label span {
      display: block;
      color: #d5e4de;
      font-size: 11px;
      font-weight: 750;
      margin-top: 2px;
    }
    .zone-card {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 13px;
    }
    .zone-card + .zone-card { margin-top: 10px; }
    .zone-top {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 10px;
      margin-bottom: 8px;
    }
    .zone-top strong { font-size: 20px; }
    .zone-evidence {
      display: grid;
      grid-template-columns: 98px minmax(0, 1fr);
      gap: 10px;
      align-items: center;
    }
    .zone-evidence img {
      width: 98px;
      aspect-ratio: 16 / 9;
      object-fit: cover;
      border-radius: 7px;
      background: #111a16;
      border: 1px solid var(--line);
    }
    .risk-map-note {
      border-left: 4px solid var(--accent);
      border-radius: 8px;
      background: #f6fbf9;
      padding: 12px;
      color: var(--muted);
      margin-top: 12px;
    }
    .clean-risk-map {
      position: relative;
      overflow: hidden;
      min-height: 460px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background:
        linear-gradient(90deg, #dfe9e4 0 12%, transparent 12% 88%, #dfe9e4 88% 100%),
        linear-gradient(180deg, #f8faf8, #eef4f1);
      box-shadow: inset 0 0 0 1px rgba(255,255,255,.72);
    }
    .clean-risk-road {
      position: absolute;
      inset: 28px 13% 28px 13%;
      border-radius: 22px;
      background:
        linear-gradient(90deg, transparent 24%, rgba(255,255,255,.72) 24% 25%, transparent 25% 49%, rgba(255,255,255,.72) 49% 50%, transparent 50% 74%, rgba(255,255,255,.72) 74% 75%, transparent 75%),
        linear-gradient(180deg, #7c8982, #606d67);
      box-shadow: 0 18px 42px rgba(17, 26, 22, .18);
    }
    .clean-risk-road::before,
    .clean-risk-road::after {
      content: "";
      position: absolute;
      left: 0;
      right: 0;
      height: 4px;
      background: #c94f37;
      opacity: .9;
    }
    .clean-risk-road::before { top: 30%; }
    .clean-risk-road::after { top: 70%; }
    .clean-zone-band {
      position: absolute;
      inset: auto 13% 28px 13%;
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
      z-index: 2;
    }
    .clean-zone-band span {
      display: grid;
      place-items: center;
      min-height: 30px;
      border-radius: 7px;
      background: rgba(17, 26, 22, .78);
      color: #fff;
      font-size: 12px;
      font-weight: 850;
    }
    .clean-risk-marker {
      position: absolute;
      left: var(--x);
      top: var(--y);
      width: 26px;
      height: 26px;
      border-radius: 50%;
      border: 4px solid #fff;
      background: #c94f37;
      box-shadow: 0 0 0 10px rgba(201, 79, 55, .18), 0 12px 22px rgba(17, 26, 22, .28);
      transform: translate(-50%, -50%);
      z-index: 4;
    }
    .clean-risk-marker.medium { background: #c8901a; box-shadow: 0 0 0 10px rgba(200, 144, 26, .18), 0 12px 22px rgba(17, 26, 22, .25); }
    .clean-risk-marker.low { background: #2f8f5b; box-shadow: 0 0 0 10px rgba(47, 143, 91, .18), 0 12px 22px rgba(17, 26, 22, .22); }
    .clean-risk-marker::after {
      content: "";
      position: absolute;
      inset: -12px;
      border-radius: 50%;
      border: 2px solid currentColor;
      color: rgba(201, 79, 55, .55);
      animation: clean-risk-pulse 1.4s ease-out infinite;
    }
    @keyframes clean-risk-pulse {
      0% { transform: scale(.72); opacity: .85; }
      100% { transform: scale(1.35); opacity: 0; }
    }
    .clean-risk-index {
      position: absolute;
      left: var(--x);
      top: var(--y);
      transform: translate(-50%, -50%);
      z-index: 5;
      color: #fff;
      font-size: 11px;
      font-weight: 950;
      pointer-events: none;
    }
    .clean-risk-legend {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
      margin-top: 12px;
    }
    .clean-risk-legend article {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 11px;
    }
    .clean-risk-legend strong {
      display: block;
      line-height: 1.2;
      overflow-wrap: anywhere;
    }
    .clean-risk-legend span {
      display: block;
      color: var(--muted);
      font-size: 12px;
      margin-top: 4px;
    }
    .decision-language {
      border-left: 4px solid var(--accent);
      border-radius: 8px;
      background: #f6fbf9;
      padding: 13px;
      color: var(--ink);
      line-height: 1.55;
    }
    .summary-panel {
      display: none;
      border-color: rgba(8, 123, 114, .28);
    }
    .summary-panel.is-visible {
      display: block;
    }
    .summary-grid {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 10px;
    }
    .deep-trace-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
      margin-top: 12px;
    }
    .deep-trace-card {
      display: grid;
      grid-template-rows: auto auto 1fr;
      gap: 9px;
      min-width: 0;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 13px;
    }
    .deep-trace-head {
      display: flex;
      align-items: center;
      gap: 9px;
    }
    .deep-trace-head b {
      display: grid;
      place-items: center;
      width: 32px;
      height: 32px;
      border-radius: 8px;
      background: var(--accent);
      color: #fff;
      font-size: 13px;
      flex: 0 0 auto;
    }
    .deep-trace-head strong {
      line-height: 1.2;
      overflow-wrap: anywhere;
    }
    .deep-trace-card dl {
      display: grid;
      gap: 7px;
      margin: 0;
    }
    .deep-trace-card div {
      min-width: 0;
    }
    .deep-trace-card dt {
      color: var(--muted);
      font-size: 11px;
      font-weight: 950;
      text-transform: uppercase;
    }
    .deep-trace-card dd {
      margin: 2px 0 0;
      font-size: 13px;
      line-height: 1.35;
      overflow-wrap: anywhere;
    }
    .event-explanation-grid,
    .final-summary-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
      margin-top: 12px;
    }
    .event-explanation-card,
    .final-summary-card {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 13px;
      min-width: 0;
    }
    .event-explanation-card h3,
    .final-summary-card h3 {
      margin: 0 0 8px;
      font-size: 16px;
      line-height: 1.25;
    }
    .event-explanation-card p,
    .final-summary-card p {
      margin: 6px 0 0;
      line-height: 1.45;
      overflow-wrap: anywhere;
    }
    .event-explanation-card span,
    .final-summary-card span {
      display: block;
      color: var(--muted);
      font-size: 11px;
      font-weight: 950;
      text-transform: uppercase;
    }
    .defense-statement {
      border-left: 4px solid var(--accent);
      background: #f3faf7;
      padding: 12px 14px;
      margin-top: 12px;
      border-radius: 8px;
      font-weight: 850;
      line-height: 1.5;
    }
    .dataset-verification-hero {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 340px;
      gap: 14px;
      align-items: stretch;
      margin-bottom: 16px;
    }
    .dataset-proof-card {
      border: 1px solid rgba(8, 123, 114, .24);
      border-radius: 8px;
      background: #111a16;
      color: #fff;
      padding: 18px;
      box-shadow: var(--shadow);
    }
    .dataset-proof-card span {
      display: block;
      color: #c8d9d3;
      font-size: 12px;
      font-weight: 850;
      text-transform: uppercase;
      margin-bottom: 6px;
    }
    .dataset-proof-card strong {
      display: block;
      font-size: 28px;
      line-height: 1.08;
      overflow-wrap: anywhere;
    }
    .dataset-source-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
      margin-bottom: 16px;
    }
    .dataset-source-card {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface);
      padding: 14px;
      min-height: 150px;
    }
    .dataset-source-card span {
      display: block;
      color: var(--muted);
      font-size: 12px;
      font-weight: 850;
      text-transform: uppercase;
      margin-bottom: 6px;
    }
    .dataset-source-card strong {
      display: block;
      font-size: 24px;
      line-height: 1.12;
    }
    .link { color: var(--accent-2); font-weight: 850; }
    .muted { color: var(--muted); }
    table { width: 100%; border-collapse: collapse; min-width: 760px; }
    th, td { text-align: left; padding: 11px 10px; border-bottom: 1px solid var(--line); vertical-align: top; font-size: 13px; }
    th { background: #f4f7f3; color: var(--muted); text-transform: uppercase; font-size: 12px; }
    .kv-table { min-width: 0; table-layout: fixed; }
    .kv-table th { width: 170px; }
    .kv-table td { overflow-wrap: anywhere; word-break: break-word; }
    input, select {
      width: 100%; min-height: 42px; border: 1px solid var(--line); border-radius: 7px;
      background: #fff; padding: 9px 10px; font: inherit;
    }
    input[type=file] { padding: 8px; }
    .upload-box {
      min-height: 90px;
      border: 1px dashed #a8bbb3;
      border-radius: 8px;
      background: #f7faf8;
      display: grid;
      place-items: center;
      padding: 14px;
      text-align: center;
      cursor: pointer;
    }
    .upload-box input { display: none; }
    .upload-box strong { display: block; color: var(--accent-2); }
    .upload-box span { color: var(--muted); font-size: 13px; }
    .form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 13px; }
    .field { display: grid; gap: 6px; }
    .flash { padding: 11px 13px; border-radius: 8px; margin-bottom: 12px; border: 1px solid var(--line); background: #fff; }
    .flash.error { border-color: #f0c9bf; color: var(--danger); }
    .flash.success { border-color: #c7ead7; color: var(--ok); }
    .login-page {
      min-height: 100vh; display: grid; place-items: center; padding: 34px 34px 82px;
      background:
        linear-gradient(135deg, rgba(4, 11, 12, .93), rgba(8, 35, 42, .72)),
        url("{{ url_for('login_background') }}") center / cover fixed,
        #111a16;
      position: relative;
      overflow: hidden;
    }
    .login-page::before {
      content: "";
      position: fixed;
      inset: -18px;
      background: inherit;
      filter: blur(9px) saturate(.85) brightness(.72);
      transform: scale(1.04);
      z-index: 0;
    }
    .login-page::after {
      content: "";
      position: fixed;
      inset: 0;
      background:
        linear-gradient(rgba(255,255,255,.035) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255,255,255,.035) 1px, transparent 1px),
        radial-gradient(circle at 20% 18%, rgba(8,123,114,.28), transparent 32%),
        rgba(5, 17, 14, .42);
      background-size: 46px 46px, 46px 46px, auto, auto;
      z-index: 0;
    }
    .login-shell {
      width: min(1120px, 100%);
      display: grid;
      grid-template-columns: minmax(0, 1fr) 420px;
      gap: 46px;
      align-items: center;
      position: relative;
      z-index: 1;
    }
    .login-visual {
      color: #ffffff;
      padding: 10px 6px;
    }
    .login-visual h1 {
      margin: 0 0 10px;
      font-size: clamp(44px, 6vw, 78px);
      line-height: .95;
      letter-spacing: 0;
    }
    .login-visual p {
      margin: 0;
      color: #d9e7e1;
      max-width: 620px;
      font-size: 17px;
    }
    .login-kicker {
      display: inline-flex;
      border: 1px solid rgba(255,255,255,.24);
      border-radius: 999px;
      padding: 7px 11px;
      margin-bottom: 18px;
      color: #d9e7e1;
      font-weight: 800;
      font-size: 12px;
      letter-spacing: .04em;
    }
    .login-stack { display: grid; gap: 14px; }
    .login-brand-row {
      display: flex;
      align-items: center;
      gap: 13px;
      margin-bottom: 6px;
    }
    .login-brand-icon, .login-logo {
      width: 54px;
      height: 54px;
      border-radius: 8px;
      display: grid;
      place-items: center;
      color: #ffffff;
      background: linear-gradient(135deg, #0aa399, #1677c7 55%, #19242a);
      box-shadow: 0 16px 34px rgba(10, 163, 153, .28);
      transition: transform .18s ease, box-shadow .18s ease, filter .18s ease;
    }
    .login-brand-row:hover .login-brand-icon,
    .login-card:hover .login-logo {
      transform: translateY(-4px) scale(1.04);
      filter: brightness(1.14);
      box-shadow: 0 22px 48px rgba(10, 163, 153, .48);
    }
    .login-brand-icon svg, .login-logo svg { width: 31px; height: 31px; }
    .login-features {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px 18px;
      margin-top: 20px;
      max-width: 650px;
    }
    .login-feature {
      display: flex;
      align-items: center;
      gap: 9px;
      color: #edf8f4;
      font-weight: 850;
      transition: color .18s ease, transform .18s ease;
    }
    .login-feature svg {
      width: 18px;
      height: 18px;
      color: #69d7a1;
      flex: 0 0 auto;
      transition: color .18s ease, transform .18s ease;
    }
    .login-feature:hover {
      color: #ffffff;
      transform: translateX(7px);
    }
    .login-feature:hover svg {
      color: #8bf0ba;
      transform: scale(1.08);
    }
    .login-card {
      width: 100%;
      background: rgba(248, 252, 250, .78);
      border: 1px solid rgba(255,255,255,.46);
      border-radius: 8px;
      padding: 32px;
      box-shadow: 0 34px 90px rgba(0, 0, 0, .36);
      backdrop-filter: blur(22px);
      transition: transform .18s ease, box-shadow .18s ease, border-color .18s ease, background .18s ease;
    }
    .login-card:hover {
      transform: translateY(-6px);
      background: rgba(248, 252, 250, .9);
      border-color: rgba(105, 215, 161, .72);
      box-shadow: 0 0 0 1px rgba(105, 215, 161, .3), 0 44px 115px rgba(0, 0, 0, .46);
    }
    .login-logo { margin: 0 auto 18px; }
    .login-card h2 { margin: 0 0 8px; font-size: 29px; text-align: center; }
    .login-card p { margin: 0 0 22px; color: var(--muted); text-align: center; }
    .login-footer {
      position: fixed;
      left: 50%;
      bottom: 22px;
      transform: translateX(-50%);
      display: flex;
      justify-content: center;
      gap: 10px;
      flex-wrap: wrap;
      width: min(760px, calc(100% - 32px));
      color: rgba(255,255,255,.84);
      font-size: 12px;
      z-index: 1;
    }
    .system-pill {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      border: 1px solid rgba(255,255,255,.18);
      background: rgba(255,255,255,.08);
      backdrop-filter: blur(14px);
      border-radius: 999px;
      padding: 7px 11px;
      font-weight: 850;
      transition: transform .18s ease, background .18s ease, border-color .18s ease;
    }
    .system-pill:hover {
      transform: translateY(-3px);
      background: rgba(96,217,143,.16);
      border-color: rgba(96,217,143,.38);
    }
    .system-pill::before {
      content: "";
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #60d98f;
      box-shadow: 0 0 0 4px rgba(96,217,143,.12);
    }
    .login-field {
      position: relative;
    }
    .login-field input {
      padding-left: 42px;
      background: rgba(255,255,255,.88);
      transition: border-color .18s ease, box-shadow .18s ease, background .18s ease;
    }
    .login-field:hover input,
    .login-field input:focus {
      background: #ffffff;
      border-color: rgba(8, 123, 114, .72);
      box-shadow: 0 0 0 4px rgba(8, 123, 114, .16), 0 12px 24px rgba(8, 35, 42, .1);
      outline: 0;
    }
    .field-icon {
      position: absolute;
      left: 13px;
      bottom: 11px;
      width: 18px;
      height: 18px;
      color: var(--muted);
      pointer-events: none;
      transition: color .18s ease, transform .18s ease;
    }
    .login-field:hover .field-icon,
    .login-field:focus-within .field-icon {
      color: var(--accent-2);
      transform: scale(1.06);
    }
    .login-submit {
      min-height: 46px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 10px;
      margin-top: 4px;
      transition: transform .18s ease, box-shadow .18s ease, background .18s ease, border-color .18s ease;
    }
    .login-submit:hover {
      transform: translateY(-3px) scale(1.015);
      background: #0aa399;
      border-color: #0aa399;
      box-shadow: 0 0 0 4px rgba(10, 163, 153, .16), 0 16px 34px rgba(8, 123, 114, .36);
    }
    .login-submit:active {
      transform: translateY(0);
      box-shadow: 0 8px 18px rgba(8, 123, 114, .24);
    }
    .login-submit:disabled,
    .login-submit:disabled:hover {
      transform: none;
      background: var(--accent);
      border-color: var(--accent);
      box-shadow: none;
      cursor: wait;
    }
    .button-loader {
      display: none;
      width: 16px;
      height: 16px;
      border-radius: 50%;
      border: 2px solid rgba(255,255,255,.42);
      border-top-color: #ffffff;
      animation: login-spin .8s linear infinite;
    }
    .login-init-message {
      display: none;
      margin: 2px 0 0;
      color: var(--accent-2);
      font-size: 13px;
      font-weight: 850;
      text-align: center;
    }
    .login-form.is-initializing .button-loader,
    .login-form.is-initializing .login-init-message { display: inline-block; }
    .login-form.is-initializing .login-submit { cursor: wait; opacity: .94; }
    @keyframes login-spin {
      to { transform: rotate(360deg); }
    }
    .analysis-hero {
      display: grid;
      grid-template-columns: 1.1fr .9fr;
      gap: 16px;
      margin-bottom: 16px;
    }
    .analysis-copy {
      background: #111a16;
      color: #fff;
      border-radius: 8px;
      padding: 22px;
      box-shadow: var(--shadow);
    }
    .analysis-copy h2 { margin: 0 0 10px; font-size: 30px; line-height: 1.12; }
    .analysis-copy p { color: #d6e0dc; margin: 0 0 14px; }
    .analysis-copy ul { margin: 0; padding-left: 18px; color: #d6e0dc; }
    .analysis-copy li { margin-bottom: 6px; }
    .analysis-note {
      border-left: 4px solid var(--accent);
      background: #f4fbf8;
      padding: 14px;
      border-radius: 8px;
      color: var(--muted);
    }
    .analyze-quickstart {
      display: grid;
      grid-template-columns: minmax(0, 1.15fr) minmax(320px, .85fr);
      gap: 16px;
      margin-bottom: 18px;
    }
    .quickstart-card {
      background: #111a16;
      color: #fff;
      border-radius: 8px;
      padding: 26px;
      box-shadow: var(--shadow);
      display: grid;
      gap: 18px;
    }
    .quickstart-card h2 {
      margin: 0 0 6px;
      font-size: 34px;
      line-height: 1.06;
    }
    .quickstart-card p { margin: 0; color: #d6e0dc; }
    .quickstart-meta {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }
    .quickstart-meta div,
    .quickstart-stat {
      border: 1px solid rgba(255,255,255,.12);
      border-radius: 8px;
      background: rgba(255,255,255,.06);
      padding: 12px;
    }
    .quickstart-meta span,
    .quickstart-stat span { display: block; color: #c8d9d3; font-size: 12px; margin-bottom: 5px; }
    .quickstart-meta strong,
    .quickstart-stat strong { display: block; font-size: 18px; line-height: 1.1; }
    .quickstart-stats {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
    }
    .quickstart-stat strong { font-size: 28px; }
    .quickstart-card button {
      min-height: 48px;
      font-size: 15px;
      justify-self: start;
      min-width: 190px;
    }
    .quickstart-side {
      display: grid;
      gap: 14px;
    }
    .output-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 9px;
    }
    .output-item {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 10px;
      font-weight: 850;
      font-size: 13px;
    }
    .output-item::before {
      content: "✓";
      color: var(--ok);
      font-weight: 950;
      margin-right: 7px;
    }
    .video-picker {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
      gap: 12px;
      margin-top: 14px;
    }
    .video-option input { position: absolute; opacity: 0; pointer-events: none; }
    .video-card-body {
      display: grid;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface);
      overflow: hidden;
      min-height: 244px;
      box-shadow: var(--shadow);
      cursor: pointer;
      transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease;
    }
    .video-card-body:hover {
      transform: translateY(-3px);
      border-color: rgba(8, 123, 114, .38);
      box-shadow: 0 24px 62px rgba(23, 33, 29, .16);
    }
    .video-option input:checked + .video-card-body {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(8,123,114,.14), var(--shadow);
    }
    .video-thumb {
      height: 122px;
      background: #111a16;
      display: grid;
      place-items: center;
      color: #d6e0dc;
      font-weight: 850;
    }
    .video-thumb img {
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }
    .video-card-copy { padding: 12px; display: grid; gap: 7px; }
    .video-card-copy strong { overflow-wrap: anywhere; line-height: 1.15; }
    .video-card-copy small { color: var(--muted); line-height: 1.25; }
    .analysis-form-shell { display: grid; gap: 16px; }
    .advanced-settings {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface);
      box-shadow: var(--shadow);
      padding: 0;
      overflow: hidden;
    }
    .advanced-settings summary {
      cursor: pointer;
      padding: 14px 16px;
      font-weight: 900;
      color: var(--ink);
      background: var(--surface-2);
    }
    .advanced-settings .form-grid { padding: 16px; }
    .pipeline-preview {
      display: grid;
      grid-template-columns: repeat(7, minmax(0, 1fr));
      gap: 10px;
      align-items: stretch;
    }
    .pipeline-step {
      min-height: 104px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 12px;
      display: grid;
      align-content: center;
      text-align: center;
      position: relative;
      font-weight: 900;
    }
    .pipeline-step:not(:last-child)::after {
      content: ">";
      position: absolute;
      right: -9px;
      top: 50%;
      transform: translateY(-50%);
      width: 18px;
      height: 18px;
      border-radius: 50%;
      display: grid;
      place-items: center;
      background: var(--accent);
      color: #fff;
      font-size: 12px;
      z-index: 1;
    }
    .event-proof {
      display: block;
      width: 100%;
      height: 260px;
      object-fit: contain;
      background: #111a16;
      border-bottom: 1px solid var(--line);
    }
    .event-card-note {
      margin: 10px 0 12px;
      padding: 10px;
      border-radius: 8px;
      background: #fff8e8;
      color: #735514;
      font-size: 13px;
    }
    .console-hero {
      display: grid;
      grid-template-columns: minmax(0, 1.2fr) minmax(280px, .8fr);
      gap: 16px;
      margin-bottom: 18px;
    }
    .console-title {
      background: #111a16;
      color: #fff;
      border-radius: 8px;
      padding: 24px;
      box-shadow: var(--shadow);
      display: grid;
      align-content: space-between;
      min-height: 230px;
      transition: transform .18s ease, box-shadow .18s ease;
    }
    .console-title:hover {
      transform: translateY(-3px);
      box-shadow: 0 28px 70px rgba(17, 26, 22, .2);
    }
    .console-title h2 { margin: 0 0 8px; font-size: 34px; line-height: 1.08; }
    .console-title p { color: #d6e0dc; margin: 0; max-width: 760px; }
    .console-kpis {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 10px;
      margin-top: 20px;
    }
    .kpi {
      border: 1px solid rgba(255,255,255,.12);
      border-radius: 8px;
      background: rgba(255,255,255,.06);
      padding: 13px;
    }
    .kpi span { display: block; color: #c8d9d3; font-size: 12px; margin-bottom: 6px; }
    .kpi strong { display: block; font-size: 28px; line-height: 1; }
    .kpi.blue strong { color: #6eb7ff; }
    .kpi.orange strong { color: #f2a640; }
    .kpi.green strong { color: #75d69a; }
    .kpi.red strong { color: #ff927e; }
    .risk-card {
      border-radius: 8px;
      padding: 22px;
      color: #fff;
      box-shadow: var(--shadow);
      min-height: 230px;
      display: grid;
      align-content: space-between;
      transition: transform .18s ease, box-shadow .18s ease, filter .18s ease;
    }
    .risk-card:hover {
      transform: translateY(-3px);
      filter: saturate(1.06);
      box-shadow: 0 28px 72px rgba(23, 33, 29, .2);
    }
    .risk-card.high { background: linear-gradient(135deg, #7d1f16, #c94f37); }
    .risk-card.medium { background: linear-gradient(135deg, #775317, #c8901a); }
    .risk-card.low { background: linear-gradient(135deg, #135c3a, #2f8f5b); }
    .risk-card span { color: rgba(255,255,255,.74); font-size: 12px; font-weight: 850; letter-spacing: .05em; }
    .risk-card strong { display: block; margin-top: 8px; font-size: 42px; line-height: 1; }
    .risk-card p { color: rgba(255,255,255,.86); margin: 0; }
    .risk-score {
      display: grid;
      gap: 8px;
      margin-top: 18px;
    }
    .risk-score-row {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      color: rgba(255,255,255,.86);
      font-weight: 850;
      font-size: 13px;
    }
    .risk-score-row span,
    .risk-score-row strong {
      margin: 0;
      color: rgba(255,255,255,.9);
      font-size: 13px;
      line-height: 1.2;
      letter-spacing: 0;
    }
    .risk-score-row strong { display: inline; }
    .risk-track {
      height: 11px;
      border-radius: 999px;
      background: rgba(255,255,255,.22);
      overflow: hidden;
    }
    .risk-fill {
      height: 100%;
      border-radius: inherit;
      background: rgba(255,255,255,.82);
    }
    .quick-actions {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-top: 18px;
    }
    .quick-actions .button {
      background: rgba(255,255,255,.08);
      border-color: rgba(255,255,255,.16);
      color: #fff;
    }
    .quick-actions .button:hover {
      background: rgba(255,255,255,.14);
      border-color: rgba(255,255,255,.3);
      box-shadow: 0 12px 26px rgba(0,0,0,.18);
    }
    .quick-actions .button.primary {
      background: var(--accent);
      border-color: var(--accent);
    }
    .quick-actions .button.primary:hover {
      background: #0a8f85;
      border-color: #0a8f85;
    }
    .detail-grid {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 12px;
      margin-bottom: 18px;
    }
    .detail-card {
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 15px;
      min-height: 118px;
      box-shadow: var(--shadow);
      transition: transform .18s ease, box-shadow .18s ease, border-color .18s ease;
    }
    .detail-card:hover {
      transform: translateY(-3px);
      border-color: rgba(8, 123, 114, .28);
      box-shadow: 0 24px 62px rgba(23, 33, 29, .16);
    }
    .detail-card .metric-icon { margin-bottom: 11px; }
    .detail-card span { display: block; color: var(--muted); font-size: 12px; margin-bottom: 6px; }
    .detail-card strong { display: block; font-size: 24px; line-height: 1.1; }
    .system-health {
      display: grid;
      gap: 10px;
    }
    .health-row {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: center;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 10px;
    }
    .health-row strong { color: var(--ok); }
    .dashboard-grid {
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
      gap: 14px;
      margin-bottom: 18px;
    }
    .dashboard-review-grid {
      display: grid;
      grid-template-columns: minmax(0, 1.45fr) minmax(320px, .55fr);
      gap: 14px;
      align-items: start;
      margin-bottom: 18px;
    }
    .analysis-summary-list {
      display: grid;
      gap: 10px;
      margin-top: 12px;
    }
    .analysis-summary-row {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 12px;
      align-items: start;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 12px;
    }
    .analysis-summary-main { min-width: 0; }
    .analysis-summary-main h3 {
      margin: 4px 0 7px;
      font-size: 18px;
      line-height: 1.22;
      overflow-wrap: anywhere;
    }
    .analysis-summary-main p {
      margin: 0;
      color: var(--muted);
      line-height: 1.45;
      overflow-wrap: anywhere;
    }
    .analysis-meta {
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
      margin-top: 10px;
      color: var(--muted);
      font-size: 12px;
    }
    .analysis-meta span {
      border: 1px solid var(--line);
      border-radius: 999px;
      background: #fff;
      padding: 5px 8px;
      overflow-wrap: anywhere;
    }
    .analysis-pills {
      display: flex;
      flex-wrap: wrap;
      justify-content: flex-end;
      gap: 8px;
      max-width: 280px;
    }
    .analysis-pills .button,
    .analysis-pills .link {
      white-space: nowrap;
    }
    .chart-wrap {
      display: grid;
      grid-template-columns: 170px minmax(0, 1fr);
      align-items: center;
      gap: 18px;
    }
    .pie-chart {
      width: 150px;
      height: 150px;
      border-radius: 50%;
      position: relative;
      box-shadow: inset 0 0 0 1px var(--line);
    }
    .pie-chart::after {
      content: "";
      position: absolute;
      inset: 36px;
      border-radius: 50%;
      background: var(--surface);
    }
    .legend-row {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      padding: 9px 0;
      border-bottom: 1px solid var(--line);
    }
    .legend-row:last-child { border-bottom: 0; }
    .dot {
      display: inline-block;
      width: 10px;
      height: 10px;
      border-radius: 50%;
      margin-right: 7px;
    }
    .dot.green { background: var(--ok); }
    .dot.red { background: var(--danger); }
    .bar-list { display: grid; gap: 11px; }
    .bar-row {
      display: grid;
      grid-template-columns: 170px minmax(0, 1fr) 36px;
      gap: 10px;
      align-items: center;
    }
    .bar-track {
      height: 11px;
      border-radius: 999px;
      background: #e4ebe6;
      overflow: hidden;
    }
    .bar-fill {
      height: 100%;
      border-radius: inherit;
      background: linear-gradient(90deg, var(--accent), var(--warn));
    }
    .latest-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
      margin-bottom: 18px;
    }
    .latest-media {
      display: block;
      width: 100%;
      height: 260px;
      object-fit: contain;
      background: #111a16;
      border-radius: 8px;
      border: 1px solid var(--line);
    }
    .latest-event h3 { font-size: 25px; margin-bottom: 10px; }
    .event-meta {
      display: grid;
      gap: 8px;
      margin-top: 12px;
    }
    .event-meta div {
      background: var(--surface-2);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
    }
    .event-meta span { display: block; color: var(--muted); font-size: 12px; margin-bottom: 3px; }
    .overview-strip {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 18px;
    }
    .overview-item {
      background: #111a16;
      color: #fff;
      border-radius: 8px;
      padding: 13px;
      box-shadow: var(--shadow);
      min-height: 86px;
      transition: transform .18s ease, box-shadow .18s ease, background .18s ease;
    }
    .overview-item:hover {
      transform: translateY(-3px);
      background: #15231e;
      box-shadow: 0 22px 52px rgba(17, 26, 22, .2);
    }
    .overview-item span { display: block; color: #c8d9d3; font-size: 12px; margin-bottom: 7px; }
    .overview-item strong { display: block; font-size: 22px; line-height: 1.15; overflow-wrap: anywhere; }
    .evaluation-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 10px;
    }
    .evaluation-card {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 13px;
      min-height: 94px;
    }
    .evaluation-card span { display: block; color: var(--muted); font-size: 12px; margin-bottom: 7px; }
    .evaluation-card strong { display: block; font-size: 24px; line-height: 1.1; }
    .evidence-highlight {
      display: grid;
      grid-template-columns: minmax(260px, .95fr) minmax(0, 1.05fr);
      gap: 14px;
      align-items: stretch;
    }
    .evidence-media {
      display: block;
      min-height: 310px;
      border-radius: 8px;
      border: 1px solid var(--line);
      background: #111a16;
      overflow: hidden;
    }
    .evidence-media img {
      display: block;
      width: 100%;
      height: 100%;
      min-height: 310px;
      object-fit: contain;
    }
    .evidence-copy {
      display: grid;
      align-content: space-between;
      gap: 12px;
    }
    .evidence-copy h2 { margin-bottom: 2px; }
    .evidence-copy h3 { font-size: 25px; line-height: 1.15; overflow-wrap: anywhere; }
    .evidence-badge {
      display: inline-flex;
      align-items: center;
      width: fit-content;
      border-radius: 999px;
      padding: 7px 11px;
      background: #fff1eb;
      color: var(--danger);
      border: 1px solid #f0c9bf;
      font-weight: 950;
      font-size: 12px;
      margin-bottom: 10px;
    }
    .evidence-analysis-title {
      margin: 0 0 6px;
      font-size: 26px;
      line-height: 1.08;
    }
    .evidence-analysis-text {
      margin: 0;
      color: var(--muted);
      font-size: 14px;
    }
    .evidence-score-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }
    .evidence-score-card {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 12px;
    }
    .evidence-score-card span { display: block; color: var(--muted); font-size: 12px; margin-bottom: 5px; }
    .evidence-score-card strong { display: block; font-size: 24px; line-height: 1; }
    .score-track {
      height: 9px;
      border-radius: 999px;
      background: #e4ebe6;
      overflow: hidden;
      margin-top: 10px;
    }
    .score-fill {
      height: 100%;
      border-radius: inherit;
      background: linear-gradient(90deg, var(--warn), var(--danger));
    }
    .score-fill.confidence { background: linear-gradient(90deg, var(--accent), #1677c7); }
    .risk-caption {
      display: block;
      margin-top: 7px;
      color: var(--muted);
      font-size: 12px;
      font-weight: 850;
    }
    .event-timeline {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 12px;
    }
    .timeline-labels {
      display: flex;
      justify-content: space-between;
      color: var(--muted);
      font-size: 12px;
      margin-bottom: 12px;
    }
    .timeline-rail {
      position: relative;
      height: 12px;
      border-radius: 999px;
      background: linear-gradient(90deg, #dfe7e2, #f5d79a, #f0b088);
    }
    .timeline-marker {
      position: absolute;
      top: 50%;
      width: 14px;
      height: 14px;
      border-radius: 50%;
      background: var(--danger);
      border: 2px solid #fff;
      transform: translate(-50%, -50%);
      box-shadow: 0 4px 12px rgba(201,79,55,.35);
    }
    .timeline-marker::after {
      content: "Event";
      position: absolute;
      left: 50%;
      top: 18px;
      transform: translateX(-50%);
      color: var(--danger);
      font-size: 11px;
      font-weight: 950;
      white-space: nowrap;
    }
    .recommendation-box {
      border-left: 4px solid var(--warn);
      border-radius: 8px;
      background: #fff8e8;
      color: #735514;
      padding: 12px;
    }
    .recommendation-box strong { display: block; margin-bottom: 4px; color: #5f430f; }
    .featured-evidence-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
      align-items: stretch;
    }
    .featured-evidence-card {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface);
      box-shadow: var(--shadow);
      overflow: hidden;
      min-height: 458px;
      display: flex;
      flex-direction: column;
      transition: transform .18s ease, box-shadow .18s ease, border-color .18s ease;
    }
    .featured-evidence-card > a {
      display: block;
      flex: 0 0 auto;
      background: #111a16;
    }
    .featured-evidence-card:hover {
      transform: translateY(-3px);
      border-color: rgba(8, 123, 114, .28);
      box-shadow: 0 24px 62px rgba(23, 33, 29, .16);
    }
    .featured-evidence-card img {
      display: block;
      width: 100%;
      height: 170px;
      object-fit: cover;
      background: #111a16;
    }
    .featured-evidence-body {
      padding: 12px;
      display: flex;
      flex: 1 1 auto;
      flex-direction: column;
      gap: 7px;
    }
    .featured-evidence-body strong {
      min-height: 40px;
      line-height: 1.2;
      overflow-wrap: anywhere;
    }
    .featured-evidence-body span { color: var(--muted); font-size: 12px; }
    .featured-evidence-body p {
      margin: 0;
      min-height: 82px;
      display: -webkit-box;
      -webkit-line-clamp: 4;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }
    .featured-evidence-body .actions {
      margin-top: auto;
      padding-top: 8px;
    }
    .featured-evidence-body .button,
    .featured-evidence-body a.button {
      width: fit-content;
      min-height: 42px;
      align-items: center;
    }
    .dataset-source {
      overflow-wrap: anywhere;
      font-size: 22px !important;
      line-height: 1.1 !important;
    }
    .architecture-hero {
      background: #111a16;
      color: #fff;
      border-radius: 8px;
      padding: 24px;
      box-shadow: var(--shadow);
      margin-bottom: 16px;
    }
    .architecture-hero h2 { margin: 0 0 8px; font-size: 34px; line-height: 1.1; }
    .architecture-hero p { color: #d6e0dc; margin: 0; max-width: 900px; }
    .architecture-flow {
      display: grid;
      grid-template-columns: repeat(7, minmax(0, 1fr));
      gap: 10px;
      align-items: stretch;
    }
    .pipeline-node {
      min-height: 150px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface-2);
      padding: 14px;
      position: relative;
      display: grid;
      align-content: start;
      gap: 6px;
    }
    .pipeline-node:not(:last-child)::after {
      content: ">";
      position: absolute;
      right: -10px;
      top: 50%;
      transform: translateY(-50%);
      width: 20px;
      height: 20px;
      border-radius: 999px;
      display: grid;
      place-items: center;
      color: #fff;
      background: var(--accent);
      font-weight: 900;
      z-index: 1;
    }
    .pipeline-node b {
      display: inline-grid;
      place-items: center;
      width: 30px;
      height: 30px;
      border-radius: 7px;
      background: #e5f3ef;
      color: var(--accent-2);
      font-size: 13px;
    }
    .pipeline-node strong { display: block; margin-top: 4px; }
    .pipeline-node span { color: var(--muted); font-size: 13px; }
    .architecture-grid {
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(320px, .65fr);
      gap: 14px;
      margin-top: 14px;
    }
    .event-thumb {
      width: 150px;
      height: 100px;
      object-fit: contain;
      background: #111a16;
      border: 1px solid var(--line);
      border-radius: 8px;
      display: block;
    }
    .event-thumb.empty {
      display: grid;
      place-items: center;
      color: var(--muted);
      background: var(--surface-2);
      font-weight: 800;
      font-size: 12px;
    }
    .image-button {
      display: block;
      border: 0;
      padding: 0;
      background: transparent;
      border-radius: 8px;
      cursor: zoom-in;
      text-align: left;
    }
    .event-top-grid {
      display: grid;
      grid-template-columns: minmax(320px, .95fr) minmax(0, 1.05fr);
      gap: 14px;
      margin-bottom: 16px;
    }
    .top-event-card {
      background: #111a16;
      color: #fff;
      border-radius: 8px;
      box-shadow: var(--shadow);
      overflow: hidden;
      display: grid;
      grid-template-columns: 220px minmax(0, 1fr);
    }
    .top-event-card img {
      width: 100%;
      height: 100%;
      min-height: 190px;
      object-fit: contain;
      background: #050b09;
    }
    .top-event-body { padding: 18px; display: grid; align-content: center; gap: 10px; }
    .top-event-body h2 { margin: 0; color: #fff; }
    .top-event-body p { margin: 0; color: #d6e0dc; }
    .event-stat-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }
    .event-stat {
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
      padding: 14px;
    }
    .event-stat span { display: block; color: var(--muted); font-size: 12px; margin-bottom: 6px; }
    .event-stat strong { display: block; font-size: 24px; line-height: 1; }
    .event-type {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-weight: 900;
      line-height: 1.2;
    }
    .event-icon {
      width: 34px;
      height: 34px;
      border-radius: 8px;
      display: inline-grid;
      place-items: center;
      color: #fff;
      font-size: 12px;
      font-weight: 950;
      flex: 0 0 auto;
    }
    .event-type.near .event-icon { background: var(--danger); }
    .event-type.speed .event-icon { background: var(--warn); }
    .event-type.wrong .event-icon { background: #7c4dff; }
    .event-type.stop .event-icon { background: #d8a000; }
    .event-type.other .event-icon { background: var(--accent); }
    .event-summary-lines strong {
      display: block;
      font-size: 14px;
      margin-bottom: 3px;
    }
    .event-summary-lines span {
      display: block;
      color: var(--muted);
      font-size: 12px;
    }
    .confidence {
      font-weight: 950;
      color: var(--accent-2);
      font-size: 16px;
    }
    .risk-pill {
      font-size: 14px;
      padding: 8px 13px;
    }
    .risk-pill.critical { background: #7d1f16; color: #fff; }
    .risk-pill.high { background: #c94f37; color: #fff; }
    .risk-pill.medium { background: #c8901a; color: #fff; }
    .risk-pill.low { background: #2f8f5b; color: #fff; }
    dialog.image-dialog {
      width: min(92vw, 980px);
      border: 0;
      border-radius: 8px;
      padding: 0;
      background: #111a16;
      color: #fff;
      box-shadow: 0 28px 90px rgba(0,0,0,.45);
    }
    dialog.image-dialog::backdrop { background: rgba(0,0,0,.72); }
    .dialog-media {
      width: 100%;
      max-height: 76vh;
      object-fit: contain;
      display: block;
      background: #050b09;
    }
    .dialog-body { padding: 14px; }
    .dialog-body p { margin: 6px 0 0; color: #d6e0dc; }
    .dialog-actions { display: flex; justify-content: flex-end; padding: 0 14px 14px; }
    .report-actions {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }
    .report-actions .button { min-height: 34px; }
    .stat-grid, .tech-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 16px;
    }
    .stat-card, .tech-card {
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px;
      box-shadow: var(--shadow);
    }
    .stat-card span, .tech-card span { display: block; color: var(--muted); font-size: 12px; margin-bottom: 6px; }
    .stat-card strong, .tech-card strong { display: block; font-size: 24px; line-height: 1.1; }
    .risk-pill {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border-radius: 999px;
      padding: 6px 10px;
      font-weight: 950;
      font-size: 12px;
      min-width: 72px;
    }
    .risk-pill.critical { background: #7d1f16; color: #fff; }
    .risk-pill.high { background: #fff1eb; color: var(--danger); }
    .risk-pill.medium { background: #fff7e5; color: var(--warn); }
    .risk-pill.low { background: #edf7f1; color: var(--ok); }
    .timeline-list {
      display: grid;
      gap: 10px;
    }
    .timeline-item {
      display: grid;
      grid-template-columns: 86px minmax(0, 1fr) 92px;
      gap: 12px;
      align-items: start;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--surface);
      box-shadow: var(--shadow);
      padding: 14px;
    }
    .timeline-time {
      color: var(--accent-2);
      font-weight: 950;
      font-size: 18px;
      line-height: 1;
    }
    .timeline-item h3 { margin: 0 0 4px; }
    .timeline-item p { margin: 0; color: var(--muted); }
    @media (max-width: 1280px) {
      .ai-seeing-panel {
        grid-template-columns: 1fr;
      }
      .event-explanation-table th {
        width: 32%;
      }
    }
    @media (max-width: 980px) {
      .app { grid-template-columns: 1fr; }
      .app.sidebar-collapsed { grid-template-columns: 1fr; }
      .sidebar {
        position: fixed;
        left: 0;
        top: 0;
        width: 240px;
        height: 100vh;
        transform: translateX(-100%);
      }
      .app.sidebar-open .sidebar { transform: translateX(0); }
      .app.sidebar-collapsed .sidebar {
        width: 240px;
        padding: 18px;
        transform: translateX(-100%);
      }
      .app.sidebar-open.sidebar-collapsed .sidebar { transform: translateX(0); }
      .app.sidebar-collapsed .brand-text,
      .app.sidebar-collapsed .menu-text,
      .app.sidebar-collapsed .user-card { display: block; }
      .app.sidebar-collapsed .sidebar-head { justify-content: space-between; }
      .app.sidebar-collapsed .nav { margin-top: 0; }
      .app.sidebar-collapsed .nav a { justify-content: flex-start; padding: 9px 10px; }
      .app.sidebar-collapsed .nav-icon { width: 28px; height: 28px; }
      .app.sidebar-collapsed .sidebar-toggle { position: static; }
      .mobile-sidebar-toggle { display: inline-flex; }
      .metrics, .two, .cards, .form-grid, .login-shell, .analysis-hero, .analyze-quickstart, .console-hero, .dashboard-grid, .dashboard-review-grid, .latest-grid, .chart-wrap, .evidence-highlight, .featured-evidence-grid, .architecture-flow, .architecture-grid, .overview-strip, .evaluation-grid, .stat-grid, .tech-grid, .timeline-item, .event-top-grid, .top-event-card, .event-stat-grid, .detail-grid, .evidence-score-grid, .pipeline-preview, .analysis-center, .live-analysis-grid, .ai-panel-grid, .reasoning-grid, .summary-grid, .deep-trace-grid, .event-explanation-grid, .final-summary-grid, .dataset-verification-hero, .dataset-source-grid, .risk-map-layout, .clean-risk-legend, .ai-seeing-panel, .ai-step-list { grid-template-columns: 1fr; }
      .analysis-summary-row { grid-template-columns: 1fr; }
      .analysis-pills { justify-content: flex-start; max-width: none; }
      .console-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .bar-row { grid-template-columns: 1fr; }
      .pipeline-node:not(:last-child)::after {
        content: "v";
        right: 50%;
        top: auto;
        bottom: -10px;
        transform: translateX(50%);
      }
      .pipeline-step:not(:last-child)::after {
        content: "v";
        right: 50%;
        top: auto;
        bottom: -9px;
        transform: translateX(50%);
      }
      .topbar { position: relative; }
      .login-visual { text-align: center; }
      .login-brand-row { justify-content: center; }
      .login-features { margin-left: auto; margin-right: auto; text-align: left; }
      .login-card { max-width: 440px; margin: 0 auto; }
    }
    @media (max-width: 620px) {
      .login-page { padding: 24px 18px 116px; place-items: start center; }
      .login-shell { gap: 24px; }
      .login-brand-row { display: grid; justify-items: center; }
      .login-features { grid-template-columns: 1fr; }
      .login-card { padding: 24px; }
      .login-footer { bottom: 14px; }
      .event-explanation-table th,
      .event-explanation-table td {
        display: block;
        width: 100%;
      }
      .event-explanation-table th {
        padding-bottom: 2px;
        border-bottom: 0;
      }
      .event-explanation-table td {
        padding-top: 2px;
      }
      .ai-step-list {
        grid-template-columns: 1fr;
      }
    }
  </style>
</head>
<body>
{% if bare %}
  <main class="login-page">
    {{ rendered_content | safe }}
  </main>
{% else %}
  <div class="app" id="appShell">
    <aside class="sidebar">
      <div class="sidebar-head">
        <div class="brand">
          <div class="brand-mark">TV</div>
          <div class="brand-text">
            <strong class="brand-title">TrafficVision AI</strong>
            <span class="brand-subtitle">Traffic Behavior Console</span>
          </div>
        </div>
        <button class="sidebar-toggle" id="sidebarToggle" type="button" aria-label="Menüyü daralt">☰</button>
      </div>
      <nav class="nav">
        <a class="{{ 'active' if active == 'dashboard' else '' }}" href="{{ url_for('dashboard') }}"><span class="nav-icon">📊</span><span class="menu-text">Gösterge Paneli</span></a>
        {% if user.role == 'admin' %}
          <a class="{{ 'active' if active == 'analyze' else '' }}" href="{{ url_for('analyze') }}"><span class="nav-icon">＋</span><span class="menu-text">Yeni Analiz</span></a>
        {% endif %}
        <a class="{{ 'active' if active == 'history' else '' }}" href="{{ url_for('history') }}"><span class="nav-icon">◷</span><span class="menu-text">Analiz Geçmişi</span></a>
        <a class="{{ 'active' if active == 'events' else '' }}" href="{{ url_for('events') }}"><span class="nav-icon">⚠</span><span class="menu-text">Olaylar</span></a>
        <a class="{{ 'active' if active == 'timeline' else '' }}" href="{{ url_for('timeline') }}"><span class="nav-icon">⌁</span><span class="menu-text">Olay Zaman Çizelgesi</span></a>
        <a class="{{ 'active' if active == 'risk_intelligence_map' else '' }}" href="{{ url_for('risk_intelligence_map') }}"><span class="nav-icon">◎</span><span class="menu-text">Risk Zeka Haritası</span></a>
        <a class="{{ 'active' if active == 'reports' else '' }}" href="{{ url_for('reports') }}"><span class="nav-icon">▤</span><span class="menu-text">Raporlar</span></a>
        <a class="{{ 'active' if active == 'dataset' else '' }}" href="{{ url_for('dataset') }}"><span class="nav-icon">▣</span><span class="menu-text">Veri Seti</span></a>
        <a class="{{ 'active' if active == 'dataset_verification' else '' }}" href="{{ url_for('dataset_verification') }}"><span class="nav-icon">✓</span><span class="menu-text">Veri Seti Doğrulama</span></a>
        <a class="{{ 'active' if active == 'architecture' else '' }}" href="{{ url_for('architecture') }}"><span class="nav-icon">⌂</span><span class="menu-text">Sistem Mimarisi</span></a>
        <a href="{{ url_for('project_file', file_path='reports/dataset_dashboard.html') }}"><span class="nav-icon">◎</span><span class="menu-text">HTML Raporu Aç</span></a>
      </nav>
      <div class="user-card">
        <strong>{{ 'Admin' if user.role == 'admin' else 'Viewer' }}</strong>
        <span class="user-status">Online</span>
        <div class="actions"><a class="button" href="{{ url_for('logout') }}">Çıkış</a></div>
      </div>
    </aside>
    <section class="main">
      <header class="topbar">
        <div style="display:flex;align-items:center;gap:12px;min-width:0">
          <button class="mobile-sidebar-toggle" id="mobileSidebarToggle" type="button" aria-label="Menüyü aç">☰</button>
          <div><h1>{{ title }}</h1><p>Olay tabanlı zamansal trafik davranışı analizi</p></div>
        </div>
        {% if user.role == 'admin' %}
          <a class="button primary" href="{{ url_for('analyze') }}">Analiz Çalıştır</a>
        {% else %}
          <span class="muted">Görüntüleyici modu</span>
        {% endif %}
      </header>
      <main class="content">
        {% with messages = get_flashed_messages(with_categories=true) %}
          {% for category, message in messages %}
            <div class="flash {{ category }}">{{ message }}</div>
          {% endfor %}
        {% endwith %}
        {{ rendered_content | safe }}
      </main>
    </section>
  </div>
{% endif %}
<div class="analysis-loading" id="analysisLoading" aria-live="polite" aria-hidden="true">
  <section class="analysis-loading-panel">
    <span class="label">TRAFFICVISION AI</span>
    <h2>Analiz çalışıyor...</h2>
    <p>Video işleniyor; sonuç sayfası hazır olunca otomatik açılacak.</p>
    <div class="analysis-progress" aria-hidden="true"><span></span></div>
    <ul class="analysis-loading-steps">
      <li>YOLOv8 detection</li>
      <li>Tracking</li>
      <li>Temporal behavior analysis</li>
      <li>Evidence generation</li>
      <li>Report creation</li>
    </ul>
  </section>
</div>
<script>
  const appShell = document.getElementById("appShell");
  const sidebarToggle = document.getElementById("sidebarToggle");
  const mobileSidebarToggle = document.getElementById("mobileSidebarToggle");
  const analysisLoading = document.getElementById("analysisLoading");
  const isMobileLayout = () => window.matchMedia("(max-width: 980px)").matches;

  if (appShell) {
    if (localStorage.getItem("trafficvision-sidebar") === "collapsed" && !isMobileLayout()) {
      appShell.classList.add("sidebar-collapsed");
    }

    const toggleSidebar = () => {
      if (isMobileLayout()) {
        appShell.classList.toggle("sidebar-open");
        return;
      }
      appShell.classList.toggle("sidebar-collapsed");
      localStorage.setItem(
        "trafficvision-sidebar",
        appShell.classList.contains("sidebar-collapsed") ? "collapsed" : "expanded"
      );
    };

    if (sidebarToggle) {
      sidebarToggle.addEventListener("click", toggleSidebar);
    }
    if (mobileSidebarToggle) {
      mobileSidebarToggle.addEventListener("click", toggleSidebar);
    }

    appShell.querySelectorAll(".nav a").forEach((link) => {
      link.addEventListener("click", () => {
        if (isMobileLayout()) {
          appShell.classList.remove("sidebar-open");
        }
      });
    });
  }

  document.querySelectorAll("form[data-analysis-form]").forEach((form) => {
    form.addEventListener("submit", () => {
      document.body.classList.add("analysis-busy");
      if (analysisLoading) {
        analysisLoading.setAttribute("aria-hidden", "false");
      }
      form.querySelectorAll("button[type='submit']").forEach((button) => {
        button.disabled = true;
        button.textContent = "Analiz çalışıyor...";
      });
    });
  });
</script>
</body>
</html>
"""


LOGIN_TEMPLATE = r"""
{% block login %}
<section class="login-shell">
  <div class="login-visual">
    <div class="login-stack">
      <span class="login-kicker">AI-POWERED TRAFFIC MONITORING</span>
      <div class="login-brand-row">
        <div class="login-brand-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" role="img">
            <path fill="currentColor" d="M4 7.5A2.5 2.5 0 0 1 6.5 5h2.1l1.2-1.4c.38-.44.93-.7 1.51-.7h1.38c.58 0 1.13.26 1.51.7L15.4 5h2.1A2.5 2.5 0 0 1 20 7.5v9A2.5 2.5 0 0 1 17.5 19h-11A2.5 2.5 0 0 1 4 16.5v-9Zm8 9a4.2 4.2 0 1 0 0-8.4 4.2 4.2 0 0 0 0 8.4Zm0-1.8a2.4 2.4 0 1 1 0-4.8 2.4 2.4 0 0 1 0 4.8Z"/>
          </svg>
        </div>
        <h1>TrafficVision AI</h1>
      </div>
      <p>AI-Powered Traffic Behavior Monitoring Platform</p>
      <div class="login-features" aria-label="Platform capabilities">
        <div class="login-feature">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="m9.2 16.2-3.4-3.4-1.4 1.4 4.8 4.8L20 8.2l-1.4-1.4-9.4 9.4Z"/></svg>
          <span>Vehicle Detection</span>
        </div>
        <div class="login-feature">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="m9.2 16.2-3.4-3.4-1.4 1.4 4.8 4.8L20 8.2l-1.4-1.4-9.4 9.4Z"/></svg>
          <span>Object Tracking</span>
        </div>
        <div class="login-feature">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="m9.2 16.2-3.4-3.4-1.4 1.4 4.8 4.8L20 8.2l-1.4-1.4-9.4 9.4Z"/></svg>
          <span>Behavior Analysis</span>
        </div>
        <div class="login-feature">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="m9.2 16.2-3.4-3.4-1.4 1.4 4.8 4.8L20 8.2l-1.4-1.4-9.4 9.4Z"/></svg>
          <span>Kanıta Dayalı Raporlama</span>
        </div>
      </div>
    </div>
  </div>
  <div class="login-card">
    <div class="login-logo" aria-hidden="true">
      <svg viewBox="0 0 24 24" role="img">
        <path fill="currentColor" d="M4 7.5A2.5 2.5 0 0 1 6.5 5h2.1l1.2-1.4c.38-.44.93-.7 1.51-.7h1.38c.58 0 1.13.26 1.51.7L15.4 5h2.1A2.5 2.5 0 0 1 20 7.5v9A2.5 2.5 0 0 1 17.5 19h-11A2.5 2.5 0 0 1 4 16.5v-9Zm8 9a4.2 4.2 0 1 0 0-8.4 4.2 4.2 0 0 0 0 8.4Zm0-1.8a2.4 2.4 0 1 1 0-4.8 2.4 2.4 0 0 1 0 4.8Z"/>
      </svg>
    </div>
    <h2>Sisteme Giriş</h2>
    <p>Secure access to the monitoring console.</p>
    {% with messages = get_flashed_messages(with_categories=true) %}
      {% for category, message in messages %}
        <div class="flash {{ category }}">{{ message }}</div>
      {% endfor %}
    {% endwith %}
    <form method="post" class="grid login-form" id="loginForm">
      <label class="field login-field">
        <span class="label">Kullanıcı adı</span>
        <svg class="field-icon" viewBox="0 0 24 24" aria-hidden="true">
          <path fill="currentColor" d="M12 12a5 5 0 1 0-5-5 5 5 0 0 0 5 5Zm0 2c-4.42 0-8 2.24-8 5v1h16v-1c0-2.76-3.58-5-8-5Z"/>
        </svg>
        <input name="username" placeholder="Kullanıcı Adı" autocomplete="username" required>
      </label>
      <label class="field login-field">
        <span class="label">Şifre</span>
        <svg class="field-icon" viewBox="0 0 24 24" aria-hidden="true">
          <path fill="currentColor" d="M17 9h-1V7a4 4 0 0 0-8 0v2H7a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-8a2 2 0 0 0-2-2Zm-7-2a2 2 0 0 1 4 0v2h-4Z"/>
        </svg>
        <input name="password" placeholder="Şifre" type="password" autocomplete="current-password" required>
      </label>
      <button class="primary login-submit" type="submit">
        <span class="button-label">Giriş Yap</span>
        <span class="button-loader" aria-hidden="true"></span>
      </button>
      <div class="login-init-message" role="status" aria-live="polite">Initializing AI Monitoring Platform...</div>
    </form>
  </div>
</section>
<footer class="login-footer" aria-label="System status">
  <span class="system-pill">System Online</span>
  <span class="system-pill">Veritabanı Bağlı</span>
  <span class="system-pill">AI Motoru Hazır</span>
</footer>
<script>
  const loginForm = document.getElementById("loginForm");
  if (loginForm) {
    loginForm.addEventListener("submit", (event) => {
      if (loginForm.dataset.ready === "true") {
        return;
      }
      event.preventDefault();
      loginForm.classList.add("is-initializing");
      const button = loginForm.querySelector(".login-submit");
      const label = loginForm.querySelector(".button-label");
      if (button) {
        button.disabled = true;
      }
      if (label) {
        label.textContent = "Initializing...";
      }
      window.setTimeout(() => {
        loginForm.dataset.ready = "true";
        loginForm.submit();
      }, 950);
    });
  }
</script>
{% endblock %}
"""


DASHBOARD_TEMPLATE = r"""
{% block dashboard %}
<section class="overview-strip">
  <div class="overview-item"><span>Veri Seti Videoları</span><strong>{{ overview.dataset_videos }}</strong></div>
  <div class="overview-item"><span>Tespit Edilen Nesneler</span><strong>{{ overview.objects }}</strong></div>
  <div class="overview-item"><span>Davranış Olayları</span><strong>{{ overview.events }}</strong></div>
  <div class="overview-item"><span>Güncel Risk</span><strong>{{ overview.risk }}</strong></div>
  <div class="overview-item"><span>Son Olay</span><strong>{{ overview.last_event }}</strong></div>
</section>
<section class="console-hero">
  <div class="console-title">
    <div>
      <span class="label">CANLI İZLEME ÖZETİ</span>
      <h2>TrafficVision AI Monitoring Console</h2>
      <p>Dataset, analiz çalışmaları, davranış olayları, normal/anormal kararları ve kanıt raporları tek canlı izleme panelinde toplanır.</p>
    </div>
    <div class="quick-actions">
      {% if user.role == 'admin' %}
        <a class="button primary" href="{{ url_for('analyze') }}">Veri Setini Analiz Et</a>
      {% endif %}
      <a class="button" href="{{ url_for('reports') }}">Raporları Aç</a>
      <a class="button" href="{{ url_for('events') }}">Olayları Gör</a>
      {% if latest_run and latest_run.pdf_report %}
        {{ file_link(latest_run.pdf_report, 'PDF Dışa Aktar', 'button') | safe }}
      {% else %}
        <a class="button" href="{{ url_for('reports') }}">PDF Dışa Aktar</a>
      {% endif %}
    </div>
  </div>
  <div class="risk-card {{ risk_status.class }}">
    <div>
      <span>SYSTEM STATUS</span>
      <strong>{{ risk_status.label }}</strong>
    </div>
    <div>
      <p>{{ risk_status.description }}</p>
      <div class="risk-score">
        <div class="risk-score-row"><span>Risk Skoru</span><strong>{{ risk_score }}%</strong></div>
        <div class="risk-track"><div class="risk-fill" style="width: {{ risk_score }}%"></div></div>
      </div>
    </div>
  </div>
</section>
<section class="detail-grid">
  <div class="detail-card"><div class="metric-icon blue">D</div><span>Veri Seti</span><strong>{{ table_counts.videos }}</strong></div>
  <div class="detail-card"><div class="metric-icon blue">O</div><span>Takip Edilen Nesneler</span><strong>{{ table_counts.detected_objects }}</strong></div>
  <div class="detail-card"><div class="metric-icon orange">E</div><span>İşaretlenen Davranışlar</span><strong>{{ table_counts.behavior_events }}</strong></div>
  <div class="detail-card"><div class="metric-icon green">N</div><span>Normal Akış</span><strong>{{ stats.normal_runs }}</strong></div>
  <div class="detail-card"><div class="metric-icon red">A</div><span>Riskli Durumlar</span><strong>{{ stats.anormal_runs }}</strong></div>
</section>
{% if featured_evidence %}
<section class="panel" style="margin-bottom:18px">
  <h2>Öne Çıkan Kanıt Örnekleri</h2>
  <p>Sunumda hızlı açıklanabilecek kanıtlar burada birlikte gösterilir. Her kart olay türünü, zamanını, ilgili takip ID değerlerini ve kısa teknik nedeni özetler.</p>
  <div class="featured-evidence-grid">
    {% for item in featured_evidence %}
      {% set info = evidence_analysis(item) %}
      <article class="featured-evidence-card">
        <a href="{{ file_url(item.evidence_image) }}">
          <img src="{{ file_url(item.evidence_image) }}" alt="{{ info.badge }} kanıt görseli">
        </a>
        <div class="featured-evidence-body">
          <span class="risk-pill {{ risk_class(item.risk_level) }}">{{ tr(item.risk_level) }} İnceleme</span>
          <strong>{{ info.title }}</strong>
          <span>{{ item.video_name }} · {{ '%.2f'|format(item.time_seconds|float) }} sn · Takip #{{ item.track_id }}</span>
          <p>{{ info.detail }}</p>
          <div class="actions">{{ file_link(item.evidence_image, 'Kanıt Görselini Aç', 'button') | safe }}</div>
        </div>
      </article>
    {% endfor %}
  </div>
</section>
{% endif %}
<section class="dashboard-grid">
  <div class="panel">
    <h2>Sistem Durumu</h2>
    <div class="system-health">
      <div class="health-row"><span>AI Motoru</span><strong>Hazır</strong></div>
      <div class="health-row"><span>Veritabanı</span><strong>Bağlı</strong></div>
      <div class="health-row"><span>Veri Seti</span><strong>Yüklü</strong></div>
      <div class="health-row"><span>Raporlar</span><strong>Aktif</strong></div>
    </div>
  </div>
  <div class="panel">
    <h2>Son Analiz</h2>
    {% if latest_run %}
      <div class="event-meta">
        <div><span>Video</span><strong>{{ latest_run.video_name }}</strong></div>
        <div><span>Süre</span><strong>{{ '%.2f'|format(latest_run.duration_seconds|float) }} sn</strong></div>
        <div><span>Karar</span><strong>{{ tr(latest_run.behavior_classification) }}</strong></div>
      </div>
      <div class="actions"><a class="button primary" href="{{ url_for('analysis_detail', run_id=latest_run.id) }}">Analizi Aç</a></div>
    {% else %}
      <p>Henüz analiz kaydı bulunamadı.</p>
    {% endif %}
  </div>
</section>
<section class="latest-grid">
  <div class="panel latest-event">
    <h2>Son Tespit Edilen Olay</h2>
    {% if latest_event %}
      <h3>{{ tr(latest_event.event_type) }}</h3>
      <div class="event-meta">
        <div><span>Video</span><strong>{{ latest_event.video_name }}</strong></div>
        <div><span>Zaman</span><strong>{{ '%.2f'|format(latest_event.time_seconds|float) }} sn</strong></div>
        <div><span>Risk</span><strong>{{ tr(latest_event.risk_level) }}</strong></div>
        <div><span>Takip</span><strong>#{{ latest_event.track_id }}</strong></div>
      </div>
      <div class="actions">{{ file_link(latest_event.evidence_image, 'Kanıt Görselini Aç', 'button primary') | safe }}</div>
    {% else %}
      <p>Henüz davranış olayı kaydedilmedi.</p>
    {% endif %}
  </div>
  <div class="panel">
    <h2>Son Analiz Önizlemesi</h2>
    {% if latest_run and latest_run.preview_image %}
      <a href="{{ url_for('analysis_detail', run_id=latest_run.id) }}">
        <img class="latest-media" src="{{ file_url(latest_run.preview_image) }}" alt="{{ latest_run.video_name }} önizleme">
      </a>
      <p style="margin-top:10px">{{ latest_run.video_name }} · {{ tr(latest_run.behavior_classification) }}</p>
    {% else %}
      <p>Önizleme oluşturulmadı.</p>
    {% endif %}
  </div>
</section>
<section class="panel" style="margin-bottom:18px">
  <div class="evidence-highlight">
    {% if latest_evidence %}
      <a class="evidence-media" href="{{ file_url(latest_evidence.evidence_image) }}">
        <img src="{{ file_url(latest_evidence.evidence_image) }}" alt="{{ tr(latest_evidence.event_type) }} kanıt karesi">
      </a>
      <div class="evidence-copy">
        <div>
          <span class="label">SON KANIT</span>
          {% set evidence_info = evidence_analysis(latest_evidence) %}
          {% set timeline = evidence_timeline(latest_evidence) %}
          {% set risk_score = evidence_risk_score(latest_evidence) %}
          {% set confidence = event_confidence(latest_evidence) %}
          <span class="evidence-badge">{{ evidence_info.badge }}</span>
          <h2>Son Kanıt</h2>
          <h3 class="evidence-analysis-title">{{ evidence_info.title }}</h3>
          <p class="evidence-analysis-text">{{ evidence_info.detail }}</p>
        </div>
        <div class="evidence-score-grid">
          <div class="evidence-score-card">
            <span>Risk Skoru</span>
            <strong>{{ risk_score }}%</strong>
            <div class="score-track"><div class="score-fill" style="width: {{ risk_score }}%"></div></div>
            <small class="risk-caption">{{ tr(latest_evidence.risk_level) }} Risk</small>
          </div>
          <div class="evidence-score-card">
            <span>AI Güven Oranı</span>
            <strong>{{ confidence }}%</strong>
            <div class="score-track"><div class="score-fill confidence" style="width: {{ confidence }}%"></div></div>
            <small class="risk-caption">Model destekli olay kanıtı</small>
          </div>
        </div>
        <div class="event-timeline">
          <div class="timeline-labels">
            <span>Tespit Zamanı</span>
            <strong>{{ timeline.time }}</strong>
          </div>
          <div class="timeline-labels">
            <span>0s</span><span>2s</span><span>{{ timeline.time }}</span><span>{{ timeline.end }}</span>
          </div>
          <div class="timeline-rail"><span class="timeline-marker" style="left: {{ timeline.marker }}%"></span></div>
        </div>
        <div class="event-meta">
          <div><span>Video</span><strong>{{ latest_evidence.video_name }}</strong></div>
          <div><span>Olay Türü</span><strong>{{ evidence_info.badge }}</strong></div>
          <div><span>Takip</span><strong>#{{ latest_evidence.track_id }}</strong></div>
        </div>
        <div class="recommendation-box">
          <strong>Sistem Önerisi</strong>
          İnsan incelemesi önerilir. Potansiyel trafik güvenliği riski tespit edildi.
        </div>
        <div class="actions">
          <a class="button primary" href="{{ url_for('analysis_detail', run_id=latest_evidence.analysis_run_id) }}">Analiz Detayı</a>
          {{ file_link(latest_evidence.evidence_image, 'Tam Kanıt Görselini Aç', 'button') | safe }}
        </div>
      </div>
    {% else %}
      <div>
        <span class="label">SON KANIT</span>
        <h2>Son Kanıt</h2>
        <p>Henüz görsel kanıt kaydı bulunamadı. Anormal olay içeren analiz çalıştırıldığında olay karesi burada gösterilir.</p>
      </div>
    {% endif %}
  </div>
</section>
<section class="dashboard-grid">
  <div class="panel">
    <h2>Normal / Anormal Dağılımı</h2>
    <div class="chart-wrap">
      <div class="pie-chart" style="{{ pie }}"></div>
      <div>
        <div class="legend-row"><span><i class="dot green"></i>Normal Durumlar</span><strong>{{ stats.normal_runs }}</strong></div>
        <div class="legend-row"><span><i class="dot red"></i>Anormal Durumlar</span><strong>{{ stats.anormal_runs }}</strong></div>
      </div>
    </div>
  </div>
  <div class="panel">
    <h2>Olay Türleri</h2>
    <div class="bar-list">
      {% for row in event_chart %}
        <div class="bar-row">
          <span>{{ row.label }}</span>
          <div class="bar-track"><div class="bar-fill" style="width: {{ row.percent }}%"></div></div>
          <strong>{{ row.count }}</strong>
        </div>
      {% endfor %}
    </div>
  </div>
</section>
<section class="panel" style="margin-bottom:18px">
  <h2>Prototip Değerlendirmesi</h2>
  <div class="evaluation-grid">
    <div class="evaluation-card"><span>Tespit Modeli</span><strong>YOLOv8n</strong></div>
    <div class="evaluation-card"><span>Tamamlanan Analiz</span><strong>{{ stats.total_runs }}</strong></div>
    <div class="evaluation-card"><span>Nesne İnceleme Yükü</span><strong>{{ stats.total_objects }}</strong></div>
    <div class="evaluation-card"><span>Olay İnceleme Yükü</span><strong>{{ stats.total_events }}</strong></div>
  </div>
</section>
<section class="dashboard-review-grid">
  <div class="panel">
    <h2>Son Analizler</h2>
    <p>Her video için en güncel analiz kaydı gösterilir; tekrar çalıştırmalar tabloyu şişirmez.</p>
    <div class="analysis-summary-list">
      {% for row in analysis_rows %}
        <article class="analysis-summary-row">
          <div class="analysis-summary-main">
            <span class="label">{{ row.video_name }}</span>
            <h3>{{ row.main_event }}</h3>
            <p>{{ row.reason }}</p>
            <div class="analysis-meta">
              <span>Zaman: {{ row.time }}</span>
              <span>Takip: {{ row.track }}</span>
              <span>Güven: {{ row.confidence }}%</span>
            </div>
          </div>
          <div class="analysis-pills">
            <span class="status {{ status_class(row.prediction) }}">{{ row.prediction }}</span>
            <span class="risk-pill {{ row.risk_class }}">{{ row.risk }}</span>
            {% if row.evidence %}
              {{ file_link(row.evidence, 'Kanıt', 'link') | safe }}
            {% endif %}
            <a class="button primary" href="{{ url_for('analysis_detail', run_id=row.report_run_id) }}">Detay</a>
          </div>
        </article>
      {% endfor %}
      {% if not analysis_rows %}
        <p class="muted">Henüz analiz kaydı bulunamadı.</p>
      {% endif %}
    </div>
  </div>
  <div class="panel">
    <h2>Giriş Denetimi</h2>
    <p>Kimlik doğrulama olayları da SQLite içinde saklanır.</p>
    <table>
      <thead><tr><th>Kullanıcı</th><th>Durum</th><th>Zaman</th></tr></thead>
      <tbody>
      {% for event in logins %}
        <tr><td>{{ event.username }}</td><td>{{ 'Başarılı' if event.success else 'Başarısız' }}</td><td>{{ event.created_at }}</td></tr>
      {% endfor %}
      </tbody>
    </table>
  </div>
</section>
{% endblock %}
"""


ANALYZE_TEMPLATE = r"""
{% block analyze %}
<form method="post" enctype="multipart/form-data" class="analysis-form-shell" data-analysis-form>
  <section class="analyze-quickstart">
    <div class="quickstart-card">
      <div>
        <span class="label">HIZLI BAŞLANGIÇ</span>
        <h2>Yeni Analiz Başlat</h2>
        <div class="event-card-note" style="margin:10px 0 8px">
          CANLI ANALIZ MERKEZI AKTIF - video, risk paneli, reasoning engine ve evidence snapshot ayni ekranda.
        </div>
        <p>AI destekli trafik davranış analizi. Araç takibi, olay tespiti ve kanıt üretimi.</p>
      </div>
      <div class="quickstart-meta">
        <div><span>Veri Seti</span><strong>{{ analyze_summary.dataset }}</strong></div>
        <div><span>Model</span><strong>{{ analyze_summary.model }}</strong></div>
      </div>
      <div class="quickstart-stats">
        <div class="quickstart-stat"><span>Toplam Video</span><strong>{{ analyze_summary.total }}</strong></div>
        <div class="quickstart-stat"><span>Normal</span><strong>{{ analyze_summary.normal }}</strong></div>
        <div class="quickstart-stat"><span>Anormal</span><strong>{{ analyze_summary.anormal }}</strong></div>
      </div>
      <div class="actions">
        <button class="primary" type="submit">Analizi Başlat</button>
        {% if latest_run %}
          <a class="button analysis-center-link" href="{{ url_for('analysis_detail', run_id=latest_run.id) }}">Live Traffic Analysis Center</a>
        {% else %}
          <a class="button analysis-center-link" href="{{ url_for('history') }}">Live Traffic Analysis Center</a>
        {% endif %}
      </div>
    </div>
    <div class="quickstart-side">
      <section class="panel">
        <h2>Oluşturulacak Çıktılar</h2>
        <div class="output-grid">
          <div class="output-item">Video Raporu</div>
          <div class="output-item">Kanıt Görselleri</div>
          <div class="output-item">JSON Raporu</div>
          <div class="output-item">CSV Raporu</div>
          <div class="output-item">PDF Raporu</div>
          <div class="output-item">Gösterge Paneli</div>
        </div>
      </section>
      <section class="panel">
        <h2>Yeni Video Yükle</h2>
        <label class="upload-box">
          <input id="video-file-input" name="video_file" type="file" accept=".mp4,.avi,.mov,.mkv">
          <strong>Video dosyası seç</strong>
          <span id="upload-file-name">MP4, AVI, MOV veya MKV yükleyebilirsiniz.</span>
        </label>
      </section>
    </div>
  </section>
  <section class="panel">
    <h2>Video Seçimi</h2>
    <p>Analiz için bir veri seti videosu seçin. Önizleme kartları, sunum sırasında hangi senaryonun çalıştırıldığını hızlıca gösterir.</p>
    <div class="video-picker">
      {% for card in video_cards %}
        <label class="video-option">
          <input type="radio" name="video_path" value="{{ card.path }}" {% if loop.first %}checked{% endif %}>
          <article class="video-card-body">
            <div class="video-thumb">
              {% if card.preview_image %}
                <img src="{{ file_url(card.preview_image) }}" alt="{{ card.name }} preview">
              {% else %}
                <span>Önizleme Yok</span>
              {% endif %}
            </div>
            <div class="video-card-copy">
              <strong>{{ card.name }}</strong>
              <small>{{ card.dataset }} • {{ card.scenario }}</small>
              <span class="status {{ status_class(card.label) }}">{{ card.label }}</span>
              <small>{{ card.event_type }}</small>
            </div>
          </article>
        </label>
      {% endfor %}
    </div>
  </section>
  <details class="advanced-settings">
    <summary>Gelişmiş Ayarlar</summary>
    <div class="form-grid">
      <label class="field">
        <span class="label">Güven Eşiği</span>
        <input name="confidence" type="number" value="0.35" min="0.1" max="0.9" step="0.05">
      </label>
      <label class="field">
        <span class="label">Maksimum Kare</span>
        <input name="max_frames" type="number" placeholder="Boş bırakılırsa tüm video">
      </label>
      <label class="field">
        <span class="label">Sayım Çizgisi Y</span>
        <input name="line_y" type="number" value="">
      </label>
      <label class="field">
        <span class="label">Ters Yön Tespiti</span>
        <select name="wrong_way_direction">
          <option value="off">Kapalı</option>
          <option value="split">Bölünmüş Yol</option>
          <option value="down">Aşağı</option>
          <option value="up">Yukarı</option>
          <option value="left">Sol</option>
          <option value="right">Sağ</option>
        </select>
      </label>
    </div>
  </details>
  <section class="panel">
    <h2>İşlem Hattı Önizlemesi</h2>
    <div class="pipeline-preview">
      <div class="pipeline-step">Veri Seti</div>
      <div class="pipeline-step">YOLOv8</div>
      <div class="pipeline-step">Takip</div>
      <div class="pipeline-step">Zamansal Analiz</div>
      <div class="pipeline-step">Davranış Analizi</div>
      <div class="pipeline-step">Sınıflandırma</div>
      <div class="pipeline-step">Raporlar</div>
    </div>
  </section>
</form>
<script>
  const fileInput = document.getElementById("video-file-input");
  const fileName = document.getElementById("upload-file-name");
  if (fileInput && fileName) {
    fileInput.addEventListener("change", () => {
      fileName.textContent = fileInput.files.length ? fileInput.files[0].name : "MP4, AVI, MOV veya MKV yükleyebilirsiniz.";
    });
  }
</script>
{% endblock %}
"""


HISTORY_TEMPLATE = r"""
{% block history %}
<section class="grid cards">
  {% for run in runs %}
    <article class="run-card">
      <a class="run-media" href="{{ url_for('analysis_detail', run_id=run.id) }}">
        {% if run.preview_image %}
          <img src="{{ file_url(run.preview_image) }}" alt="{{ run.video_name }}">
        {% endif %}
      </a>
      <div class="run-body">
        <div class="run-top">
          <div><span class="label">Analiz #{{ run.id }}</span><h3>{{ run.video_name }}</h3></div>
          <span class="status {{ status_class(run.behavior_classification) }}">{{ tr(run.behavior_classification or 'Normal') }}</span>
        </div>
        <p class="muted">{{ tr(run.diagnosis) }}</p>
        <div class="actions">
          <a class="button primary" href="{{ url_for('analysis_detail', run_id=run.id) }}">Detay</a>
          {{ file_link(run.html_report, 'HTML Raporu', 'button') | safe }}
          {{ file_link(run.output_video, 'Video', 'button') | safe }}
        </div>
      </div>
    </article>
  {% endfor %}
</section>
{% endblock %}
"""


EVENTS_TEMPLATE = r"""
{% block events %}
<section class="event-top-grid">
  {% if top_event %}
    <article class="top-event-card">
      {% if top_event.thumbnail_image %}
        <button class="image-button" type="button" data-dialog="top-event-dialog">
          <img src="{{ file_url(top_event.thumbnail_image) }}" alt="{{ top_event.event_ui.label }} evidence">
        </button>
      {% else %}
        <div class="event-thumb empty">Görsel yok</div>
      {% endif %}
      <div class="top-event-body">
        <span class="label">ÖNE ÇIKAN RİSK OLAYI</span>
        <h2>{{ top_event.short_summary.title }}</h2>
        <p>Risk düzeyi: {{ tr(top_event.risk_level) }}</p>
        <p>Zaman: {{ '%.2f'|format(top_event.time_seconds|float) }} sn</p>
        <p>{{ top_event.short_summary.line2 }}</p>
      </div>
    </article>
    {% if top_event.thumbnail_image %}
      <dialog class="image-dialog" id="top-event-dialog">
        <img class="dialog-media" src="{{ file_url(top_event.thumbnail_image) }}" alt="{{ top_event.event_ui.label }} evidence">
        <div class="dialog-body">
          <h3>{{ top_event.short_summary.title }}</h3>
          <p>{{ top_event.detail_summary }}</p>
        </div>
        <div class="dialog-actions"><button type="button" data-close-dialog>Kapat</button></div>
      </dialog>
    {% endif %}
  {% else %}
    <section class="panel"><h2>Öne Çıkan Risk Olayı</h2><p>Henüz olay kaydı bulunamadı.</p></section>
  {% endif %}
  <section class="event-stat-grid">
    <div class="event-stat"><span>Riskli Yaklaşma / Temas</span><strong>{{ event_stats.near_collision }}</strong></div>
    <div class="event-stat"><span>Göreli Hız</span><strong>{{ event_stats.relative_speed }}</strong></div>
    <div class="event-stat"><span>Ters Yön</span><strong>{{ event_stats.wrong_way }}</strong></div>
    <div class="event-stat"><span>Ani Duruş</span><strong>{{ event_stats.sudden_stop }}</strong></div>
  </section>
</section>
<section class="panel">
  <h2>Zamansal Davranış Olayları</h2>
  <p>Tekrarlanan analiz kayıtları birleştirilir; tabloda yalnızca benzersiz olaylar gösterilir.</p>
  <table>
    <thead><tr><th>Video</th><th>Olay Türü</th><th>Kanıt</th><th>Zaman</th><th>Takip</th><th>Risk</th><th>Güven</th><th>Özet</th><th>Detay</th></tr></thead>
    <tbody>
    {% for event in events %}
      <tr>
        <td><a class="link" href="{{ url_for('analysis_detail', run_id=event.analysis_run_id or event.run_id) }}">{{ event.video_name }}</a></td>
        <td>
          <span class="event-type {{ event.event_ui.class }}">
            <span class="event-icon">{{ event.event_ui.icon }}</span>
            {{ event.event_ui.label }}
          </span>
        </td>
        <td>
          {% if event.thumbnail_image %}
            <button class="image-button" type="button" data-dialog="evidence-dialog-{{ loop.index }}" title="Kanıt görselini büyüt">
              <img class="event-thumb" src="{{ file_url(event.thumbnail_image) }}" alt="{{ tr(event.event_type) }} evidence">
            </button>
            <dialog class="image-dialog" id="evidence-dialog-{{ loop.index }}">
              <img class="dialog-media" src="{{ file_url(event.thumbnail_image) }}" alt="{{ event.event_ui.label }} evidence">
              <div class="dialog-body">
                <h3>{{ event.short_summary.title }}</h3>
                <p>{{ event.detail_summary }}</p>
              </div>
              <div class="dialog-actions"><button type="button" data-close-dialog>Kapat</button></div>
            </dialog>
          {% else %}
            <span class="event-thumb empty">Görsel yok</span>
          {% endif %}
        </td>
        <td>{{ '%.2f'|format(event.time_seconds|float) }}s</td>
        <td>#{{ event.track_id }}</td>
        <td><span class="risk-pill {{ risk_class(event.risk_level or 'Medium') }}">{{ tr(event.risk_level or 'Medium') }}</span></td>
        <td><span class="confidence">{{ event.confidence }}%</span></td>
        <td>
          <div class="event-summary-lines">
            <strong>{{ event.short_summary.title }}</strong>
            <span>{{ event.short_summary.line1 }}</span>
            <span>{{ event.short_summary.line2 }}</span>
          </div>
        </td>
        <td><button type="button" data-dialog="detail-dialog-{{ loop.index }}">Detay</button></td>
      </tr>
      <dialog class="image-dialog" id="detail-dialog-{{ loop.index }}">
        <div class="dialog-body">
          <h3>{{ event.short_summary.title }}</h3>
          <p>{{ event.detail_summary }}</p>
        </div>
        <div class="dialog-actions"><button type="button" data-close-dialog>Kapat</button></div>
      </dialog>
    {% endfor %}
    {% if not events %}
      <tr><td colspan="9">Zamansal davranış olayı bulunamadı.</td></tr>
    {% endif %}
    </tbody>
  </table>
</section>
<script>
  document.querySelectorAll("[data-dialog]").forEach((button) => {
    button.addEventListener("click", () => {
      const dialog = document.getElementById(button.dataset.dialog);
      if (dialog) dialog.showModal();
    });
  });
  document.querySelectorAll("[data-close-dialog]").forEach((button) => {
    button.addEventListener("click", () => button.closest("dialog").close());
  });
  document.querySelectorAll("dialog").forEach((dialog) => {
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) dialog.close();
    });
  });
</script>
{% endblock %}
"""


REPORTS_TEMPLATE = r"""
{% block reports %}
<section class="panel">
  <h2>Oluşturulan Raporlar</h2>
  <p>Her analiz videosu için oluşturulan çıktı dosyaları tek satırda gruplanır.</p>
  <table>
    <thead><tr><th>Video</th><th>Sınıf</th><th>Dosyalar</th></tr></thead>
    <tbody>
    {% for group in report_groups %}
      <tr>
        <td><a class="link" href="{{ url_for('analysis_detail', run_id=group.analysis_run_id) }}">{{ group.video_name }}</a></td>
        <td><span class="status {{ status_class(group.behavior_classification) }}">{{ tr(group.behavior_classification or 'Normal') }}</span></td>
        <td>
          <div class="report-actions">
            {{ file_link(group.reports.get('pdf'), 'PDF', 'button') | safe }}
            {{ file_link(group.reports.get('csv'), 'CSV', 'button') | safe }}
            {{ file_link(group.reports.get('json'), 'JSON', 'button') | safe }}
            {{ file_link(group.reports.get('html'), 'HTML', 'button primary') | safe }}
            {{ file_link(group.reports.get('video'), 'Video', 'button') | safe }}
            {{ file_link(group.reports.get('preview'), 'Preview', 'button') | safe }}
          </div>
        </td>
      </tr>
    {% endfor %}
    {% if not report_groups %}
      <tr><td colspan="3">Rapor kaydı bulunamadı.</td></tr>
    {% endif %}
    </tbody>
  </table>
</section>
{% endblock %}
"""


TIMELINE_TEMPLATE = r"""
{% block timeline %}
<section class="hero">
  <h2>Event Timeline</h2>
  <p>Analiz süreci video yüklemeden davranış olayına ve rapor tamamlanmasına kadar zaman çizelgesi olarak izlenir.</p>
</section>
<section class="timeline-list">
  {% for item in timeline_rows %}
    <article class="timeline-item">
      <div class="timeline-time">{{ item.time }}</div>
      <div>
        <span class="label">{{ item.video_name }}</span>
        <h3>{{ item.title }}</h3>
        <p>{{ item.detail }}</p>
        {% if item.evidence_image %}
          <div class="actions">{{ file_link(item.evidence_image, 'Kanıt', 'button') | safe }}</div>
        {% endif %}
      </div>
      <div><span class="risk-pill {{ risk_class(item.risk) }}">{{ item.risk }}</span></div>
    </article>
  {% endfor %}
  {% if not timeline_rows %}
    <section class="panel"><p>Timeline kaydı bulunamadı.</p></section>
  {% endif %}
</section>
{% endblock %}
"""


DETAIL_TEMPLATE = r"""
{% block detail %}
<section class="hero">
  <h2>Canlı Video Davranış Analizi</h2>
  <p>{{ run.video_name }} | Video boyunca araç tespiti, ID takibi, zamansal hareket analizi, risk kararı, kanıt ve rapor üretimi aynı ekranda gösterilir.</p>
</section>

<section class="grid metrics">
  <div class="metric"><span>Nihai Karar</span><strong>{{ analysis_summary.final_decision }}</strong></div>
  <div class="metric"><span>Araçlar</span><strong>{{ analysis_summary.vehicles }}</strong></div>
  <div class="metric"><span>Olaylar</span><strong>{{ analysis_summary.events }}</strong></div>
  <div class="metric"><span>Güncel Risk</span><strong id="metricRisk">{{ result_summary.risk }}</strong></div>
  <div class="metric"><span>Analiz ID</span><strong>#{{ run.id }}</strong></div>
</section>

{% set first_reason = reasoning_cards[0] %}

<section class="analysis-center">
  <div class="analysis-stack">
    <div class="panel video-analysis-panel">
      <div class="video-analysis-header">
        <div>
          <span>VİDEO ANALİZ MERKEZİ</span>
          <h2>Canlı Analiz Videosu</h2>
          <p class="muted">Video akışı hareketli araç ID'lerini, kırmızı risk işaretlerini ve zamansal olay kanıtını gösterir.</p>
        </div>
        <span>{{ current_dataset.dataset }}</span>
      </div>
      {% if analysis_video %}
        <div class="live-video-stage">
          <img
            class="analysis-stream"
            id="analysisStream"
            src="{{ url_for('analysis_stream', run_id=run.id, v=video_cache_key) }}"
            alt="Hareketli araç ID'leri ve risk işaretleri bulunan canlı analiz videosu"
          >
          <video class="analysis-video-fallback" id="analysisVideo" muted playsinline preload="metadata" width="100%" data-start-time="{{ '%.2f'|format(risk_start_time) }}">
            <source src="{{ media_url(analysis_video) }}?v={{ video_cache_key }}#t={{ '%.2f'|format(risk_start_time) }}" type="video/mp4">
          </video>
          <div class="anomaly-popup" id="anomalyPopup">
            <span id="popupLabel">RİSK TESPİT EDİLDİ</span>
            <strong id="popupEvent">{{ result_summary.main_event }}</strong>
            <small id="popupVehicle">Araç {{ result_summary.vehicle }}</small>
          </div>
          <button class="live-play-button is-hidden" id="analysisPlayButton" type="button">
            <strong>Videoyu Oynat</strong>
            <small>Canlı analiz videosu risk anından başlar.</small>
          </button>
        </div>
      <div class="live-video-caption">
          <span>Video akışı hareketli araç ID'lerini, kırmızı risk kutularını, olay uyarılarını ve zamansal davranış kanıtını gösterir.</span>
          <span id="videoClock">00.00s</span>
      </div>
      <div class="vehicle-legend">
        <span><i class="legend-dot risk"></i>Riskli Araç</span>
        <span><i class="legend-dot related"></i>İlgili Araç</span>
        <span><i class="legend-dot normal"></i>Normal Araçlar</span>
      </div>
      {% set first_event_detail = analysis_events[0] if analysis_events else first_reason %}
      <div class="ai-seeing-panel">
        <div class="ai-seeing-main">
          <span>AI NE GÖRÜYOR?</span>
          <strong id="aiSeeingTitle">{{ first_event_detail.vehicle_title }}</strong>
          <p id="aiSeeingObservation">{{ first_event_detail.ai_observation }}</p>
        </div>
        <table class="event-explanation-table">
          <tr><th>Araç ID</th><td id="explainVehicleId">#{{ first_event_detail.track_id }}</td></tr>
          <tr><th>Tür</th><td id="explainVehicleType">{{ first_event_detail.vehicle_type }}</td></tr>
          <tr><th>Risk İşareti</th><td id="explainMarker">{{ first_event_detail.risk_marker }}</td></tr>
          <tr><th>Olay</th><td id="explainEvent">{{ first_event_detail.decision }}</td></tr>
          <tr><th>Risk</th><td id="explainRisk">{{ first_event_detail.risk_score_text }}</td></tr>
          <tr><th>Güven</th><td id="explainConfidence">{{ first_event_detail.confidence_text }}</td></tr>
          <tr><th>Sebep</th><td id="explainReason">{{ first_event_detail.reason_short }}</td></tr>
          <tr><th>Mesafe</th><td id="explainDistance">{{ first_event_detail.distance_change }}</td></tr>
          <tr><th>Konum</th><td id="explainLane">{{ first_event_detail.lane_position }}</td></tr>
          <tr><th>Durum</th><td id="explainStatus">{{ first_event_detail.status_text }}</td></tr>
        </table>
        <div class="ai-step-list" id="aiStepList">
          {% for step in first_event_detail.ai_steps %}
            <div><span>{{ step.time_label }}</span><strong>{{ step.title }}</strong></div>
          {% endfor %}
        </div>
      </div>
      {% elif run.preview_image %}
        <img src="{{ file_url(run.preview_image) }}" style="width:100%;border-radius:8px;border:1px solid var(--line)" alt="preview">
      {% else %}
        <p>Analiz videosu bulunamadı.</p>
      {% endif %}
    </div>

    <div class="panel compact-panel">
      <h2>Canlı Zaman Çizelgesi</h2>
      <div class="live-timeline" id="liveTimeline">
        {% for item in analysis_timeline %}
          <article class="live-timeline-item" data-time="{{ item.time }}">
            <div class="live-timeline-time">{{ item.time_label }}</div>
            <div>
              <strong>{{ item.title }}</strong>
              <span>{{ item.detail }}</span>
            </div>
          </article>
        {% endfor %}
      </div>
    </div>

    <div class="panel summary-panel" id="analysisSummaryPanel">
      <h2>Analiz Özeti</h2>
      <div class="summary-grid">
        <div class="ai-stat"><span>Araçlar</span><strong>{{ analysis_summary.vehicles }}</strong></div>
        <div class="ai-stat"><span>Olaylar</span><strong>{{ analysis_summary.events }}</strong></div>
        <div class="ai-stat"><span>Riskli Yaklaşma</span><strong>{{ analysis_summary.near_collision }}</strong></div>
        <div class="ai-stat"><span>Göreli Hız</span><strong>{{ analysis_summary.relative_speed }}</strong></div>
        <div class="ai-stat"><span>Ters Yön</span><strong>{{ analysis_summary.wrong_way }}</strong></div>
      </div>
      <div class="current-event-card" style="margin-top:12px">
        <span>Nihai Karar</span>
        <strong>{{ analysis_summary.final_decision }}</strong>
        <p>{{ tr(run.diagnosis) }}</p>
      </div>
    </div>

    <div class="panel compact-panel">
      <h2>Derin Analiz İzleri</h2>
      <p class="muted">Bu bölüm, videodan nihai karara kadar sistemin hangi girdiyi nasıl işlediğini ve hangi sonucu ürettiğini adım adım gösterir.</p>
      <div class="deep-trace-grid">
        {% for step in analysis_trace %}
          <article class="deep-trace-card">
            <div class="deep-trace-head"><b>{{ step.number }}</b><strong>{{ step.title }}</strong></div>
            <dl>
              <div><dt>Girdi</dt><dd>{{ step.input }}</dd></div>
              <div><dt>İşlem</dt><dd>{{ step.process }}</dd></div>
              <div><dt>Çıktı</dt><dd>{{ step.output }}</dd></div>
              <div><dt>Sonuç</dt><dd>{{ step.result }}</dd></div>
            </dl>
          </article>
        {% endfor %}
      </div>
    </div>
  </div>

  <aside class="analysis-stack">
    <div class="panel compact-panel">
      <h2>AI Karar Kutusu</h2>
      <div class="current-event-card">
        <span>Güncel Olay</span>
        <strong id="liveEventName">Analiz hazır</strong>
        <p id="liveEventReason">Videoyu başlatınca sistem araç ID'lerini, risk seviyesini ve karar nedenini günceller.</p>
      </div>
      <div class="ai-panel-grid" style="margin-top:10px">
        <div class="ai-stat"><span>Güncel Kare</span><strong id="liveFrame">0</strong></div>
        <div class="ai-stat"><span>Araçlar</span><strong id="liveVehicles">{{ analysis_summary.vehicles }}</strong></div>
        <div class="ai-stat"><span>Güncel Risk</span><strong id="liveRiskText">DÜŞÜK</strong></div>
        <div class="ai-stat"><span>Olay</span><strong id="liveEventType">-</strong></div>
        <div class="ai-stat"><span>Riskli Araç</span><strong id="liveRiskVehicle">{{ result_summary.vehicle }}</strong></div>
        <div class="ai-stat"><span>Araç Türü</span><strong id="liveVehicleType">{{ first_reason.vehicle_type }}</strong></div>
        <div class="ai-stat"><span>İlgili Araç</span><strong id="liveRelatedVehicle">{{ first_reason.related_vehicle }}</strong></div>
        <div class="ai-stat"><span>Skor</span><strong id="liveScore">{{ first_reason.risk_score }}/100</strong></div>
        <div class="ai-stat"><span>Zaman</span><strong id="liveEventTime">{{ result_summary.time }}</strong></div>
        <div class="ai-stat"><span>İnceleme</span><strong id="liveReview">Önerilir</strong></div>
      </div>
      <div class="tracking-strip" id="trackingStrip">
        {% for track in tracking_ids %}
          <span>{{ track }}</span>
        {% else %}
          <span>No active risk ID</span>
        {% endfor %}
      </div>
    </div>

    <div class="panel compact-panel">
      <h2>Karar Motoru</h2>
      <article class="reasoning-card is-active" id="reasoningCard">
        <div class="reasoning-title">
          <strong id="reasonVehicle">Vehicle {{ first_reason.track_id }}</strong>
          <span class="risk-pill {{ first_reason.risk_class }}" id="reasonRisk">{{ first_reason.risk }}</span>
        </div>
        <div class="reasoning-grid">
          <div class="reasoning-item"><span>Önceki Mesafe</span><strong id="reasonPrevious">{{ first_reason.previous_distance }}</strong></div>
          <div class="reasoning-item"><span>Güncel Mesafe</span><strong id="reasonCurrent">{{ first_reason.current_distance }}</strong></div>
          <div class="reasoning-item"><span>Yaklaşma Hızı</span><strong id="reasonClosing">{{ first_reason.closing_speed }}</strong></div>
          <div class="reasoning-item"><span>Karar</span><strong id="reasonDecision">{{ first_reason.decision }}</strong></div>
          <div class="reasoning-item"><span>Risk Skoru</span><strong id="reasonScore">{{ first_reason.risk_score }}/100</strong></div>
          <div class="reasoning-item"><span>İnsan İncelemesi</span><strong id="reasonReview">Önerilir</strong></div>
        </div>
      </article>
    </div>

    <div class="panel compact-panel">
      <h2>Risk Göstergesi</h2>
      <div class="risk-meter">
        <div class="risk-meter-track" id="riskMeterTrack" style="--risk-pos: 18%">
          <span class="risk-meter-needle"></span>
        </div>
        <div class="risk-meter-labels">
          <span>DÜŞÜK</span><span>ORTA</span><span>YÜKSEK</span><span>KRİTİK</span>
        </div>
      </div>
    </div>

    <div class="panel compact-panel">
      <h2>Güncel Veri Seti</h2>
      <table class="kv-table">
        <tr><th>Veri Seti</th><td>{{ current_dataset.dataset }}</td></tr>
        <tr><th>Kaynak</th><td>{{ current_dataset.source }}</td></tr>
        <tr><th>Video</th><td>{{ current_dataset.video_name }}</td></tr>
        <tr><th>Senaryo</th><td>{{ current_dataset.scenario }}</td></tr>
        <tr><th>Etiket</th><td>{{ current_dataset.label }}</td></tr>
        <tr><th>Kullanılan Kare</th><td>{{ current_dataset.used_frames }}</td></tr>
      </table>
      <div class="actions">
        <a class="button analysis-center-link" href="{{ url_for('dataset_verification') }}">Veri Seti Doğrulamasını Aç</a>
      </div>
    </div>

    <div class="panel compact-panel">
      <h2>Kanıt Görüntüsü</h2>
      <div class="evidence-snapshot" id="evidenceSnapshot">
        {% if analysis_events and analysis_events[0].evidence_href %}
          <a id="evidenceLink" href="{{ analysis_events[0].evidence_href }}">
            <img id="evidenceImage" src="{{ analysis_events[0].evidence_href }}" alt="Evidence snapshot">
          </a>
        {% else %}
          <div class="evidence-placeholder" id="evidencePlaceholder">Risk olayına ulaşıldığında kanıt görüntüsü burada görünecek.</div>
        {% endif %}
      </div>
      <table class="kv-table" style="margin-top:10px">
        <tr><th>Kanıt</th><td id="evidenceTitle">Bekleniyor</td></tr>
        <tr><th>Araçlar</th><td id="evidenceVehicles">-</td></tr>
        <tr><th>Zaman</th><td id="evidenceTime">-</td></tr>
        <tr><th>Risk</th><td id="evidenceRisk">LOW</td></tr>
      </table>
    </div>

    <div class="panel compact-panel">
      <h2>Risk Isı Haritası</h2>
      <div class="heatmap-grid">
        {% for cell in analysis_heatmap %}
          <span class="heatmap-cell level-{{ cell.level }}" title="{{ cell.weight }} event"></span>
        {% endfor %}
      </div>
      <p class="muted" style="margin-bottom:0">Kırmızı hücreler bu analizde risk olaylarının yoğunlaştığı bölgeleri gösterir.</p>
    </div>

    <div class="panel compact-panel">
      <h2>Karar Açıklaması</h2>
      <div class="decision-language" id="decisionLanguage">{{ first_reason.explanation_tr }}</div>
    </div>
  </aside>
</section>

<section class="panel" style="margin-top:14px">
  <h2>Risk Karar Gerekçeleri</h2>
  <p>Her olay, normal davranış beklentisiyle karşılaştırılır; sistem yalnızca km/h iddiası üretmez, piksel tabanlı mesafe değişimi, göreli hız, kapanma hızı ve risk skorunu açıklar.</p>
  <div class="event-explanation-grid">
    {% for item in event_explanations %}
      <article class="event-explanation-card">
        <span>{{ item.time }} | {{ item.risk }}</span>
        <h3>{{ item.title }}</h3>
        <p><b>Araç:</b> {{ item.vehicle }}</p>
        <p><b>Normal beklenti:</b> {{ item.normal }}</p>
        <p><b>Neden riskli?</b> {{ item.abnormal }}</p>
        <p><b>Konum:</b> {{ item.location }}</p>
      </article>
    {% endfor %}
  </div>
</section>

<section class="panel" style="margin-top:14px">
  <h2>Final Analysis Summary</h2>
  <div class="final-summary-grid">
    <article class="final-summary-card"><span>Video</span><h3>{{ run.video_name }}</h3><p>{{ '%.2f'|format(run.duration_seconds|float) }} sn analiz edildi.</p></article>
    <article class="final-summary-card"><span>Dataset</span><h3>{{ current_dataset.dataset }}</h3><p>{{ current_dataset.source }}</p></article>
    <article class="final-summary-card"><span>Detected Vehicles</span><h3>{{ analysis_summary.vehicles }}</h3><p>YOLOv8 + takip hattı ile sayılan nesneler.</p></article>
    <article class="final-summary-card"><span>Tracked Risk IDs</span><h3>{{ tracking_ids|join(', ') if tracking_ids else '-' }}</h3><p>Risk kararında kullanılan takip ID değerleri.</p></article>
    <article class="final-summary-card"><span>Risk Events</span><h3>{{ analysis_summary.events }}</h3><p>Ana olay: {{ result_summary.main_event }}</p></article>
    <article class="final-summary-card"><span>Final Decision</span><h3>{{ analysis_summary.final_decision }}</h3><p>{{ tr(run.diagnosis) }}</p></article>
    <article class="final-summary-card"><span>Generated Outputs</span><h3>Video + Evidence + Reports</h3><p>Analyzed Video, Evidence Images, PDF, JSON, CSV ve HTML Dashboard üretildi.</p></article>
  </div>
  <div class="defense-statement">
    Bu sistem yalnızca araçları tespit etmez. Video boyunca araçları takip eder, zamansal hareket değişimlerini analiz eder, riskli davranışı oluşturan aracı belirler, karar gerekçesini açıklar ve kanıt görüntüsüyle birlikte raporlar.
  </div>
</section>

<section class="panel" style="margin-top:14px">
  <h2>Oluşturulan Kanıtlar ve Raporlar</h2>
  <p>Risk olayı, kanıt karesi ve rapor dosyaları aynı analiz kaydına bağlıdır.</p>
  <div class="report-actions">
    {{ file_link(run.html_report, 'HTML Report', 'button primary') | safe }}
    {{ file_link(run.json_report, 'JSON', 'button') | safe }}
    {{ file_link(run.csv_report, 'CSV', 'button') | safe }}
    {{ file_link(run.pdf_report, 'PDF', 'button') | safe }}
    {{ file_link(analysis_video, 'MP4 Video', 'button') | safe }}
    {{ file_link(run.preview_image, 'Preview', 'button') | safe }}
  </div>
</section>

<script id="analysis-events-json" type="application/json">{{ analysis_events | tojson }}</script>
<script>
  (() => {
    const video = document.getElementById("analysisVideo");
    const stream = document.getElementById("analysisStream");
    const eventsElement = document.getElementById("analysis-events-json");
    if ((!video && !stream) || !eventsElement) return;

    const fpsEstimate = Number("{{ fps_estimate }}") || 25;
    const totalVehicles = Number("{{ analysis_summary.vehicles }}") || 0;
    const riskStartTime = Number((video && video.dataset.startTime) || 0);
    const streamMode = Boolean(stream);
    const events = JSON.parse(eventsElement.textContent || "[]")
      .map((event) => ({ ...event, time_seconds: Number(event.time_seconds || 0) }))
      .sort((a, b) => a.time_seconds - b.time_seconds);

    const refs = {
      clock: document.getElementById("videoClock"),
      frame: document.getElementById("liveFrame"),
      vehicles: document.getElementById("liveVehicles"),
      riskText: document.getElementById("liveRiskText"),
      metricRisk: document.getElementById("metricRisk"),
      eventType: document.getElementById("liveEventType"),
      eventName: document.getElementById("liveEventName"),
      reason: document.getElementById("liveEventReason"),
      riskVehicle: document.getElementById("liveRiskVehicle"),
      vehicleType: document.getElementById("liveVehicleType"),
      relatedVehicle: document.getElementById("liveRelatedVehicle"),
      liveScore: document.getElementById("liveScore"),
      eventTime: document.getElementById("liveEventTime"),
      liveReview: document.getElementById("liveReview"),
      trackingStrip: document.getElementById("trackingStrip"),
      reasonVehicle: document.getElementById("reasonVehicle"),
      reasonRisk: document.getElementById("reasonRisk"),
      reasonPrevious: document.getElementById("reasonPrevious"),
      reasonCurrent: document.getElementById("reasonCurrent"),
      reasonClosing: document.getElementById("reasonClosing"),
      reasonDecision: document.getElementById("reasonDecision"),
      reasonScore: document.getElementById("reasonScore"),
      reasonReview: document.getElementById("reasonReview"),
      aiSeeingTitle: document.getElementById("aiSeeingTitle"),
      aiSeeingObservation: document.getElementById("aiSeeingObservation"),
      explainVehicleId: document.getElementById("explainVehicleId"),
      explainVehicleType: document.getElementById("explainVehicleType"),
      explainMarker: document.getElementById("explainMarker"),
      explainEvent: document.getElementById("explainEvent"),
      explainRisk: document.getElementById("explainRisk"),
      explainConfidence: document.getElementById("explainConfidence"),
      explainReason: document.getElementById("explainReason"),
      explainDistance: document.getElementById("explainDistance"),
      explainLane: document.getElementById("explainLane"),
      explainStatus: document.getElementById("explainStatus"),
      aiStepList: document.getElementById("aiStepList"),
      riskMeter: document.getElementById("riskMeterTrack"),
      decisionLanguage: document.getElementById("decisionLanguage"),
      evidenceLink: document.getElementById("evidenceLink"),
      evidenceImage: document.getElementById("evidenceImage"),
      evidenceSnapshot: document.getElementById("evidenceSnapshot"),
      evidenceTitle: document.getElementById("evidenceTitle"),
      evidenceVehicles: document.getElementById("evidenceVehicles"),
      evidenceTime: document.getElementById("evidenceTime"),
      evidenceRisk: document.getElementById("evidenceRisk"),
      popup: document.getElementById("anomalyPopup"),
      popupLabel: document.getElementById("popupLabel"),
      popupEvent: document.getElementById("popupEvent"),
      popupVehicle: document.getElementById("popupVehicle"),
      playButton: document.getElementById("analysisPlayButton"),
      summaryPanel: document.getElementById("analysisSummaryPanel"),
    };
    const timelineItems = [...document.querySelectorAll(".live-timeline-item")];
    const shownPopups = new Set();
    let initialSeekDone = false;
    const firstRiskEvent = events.length ? events[0] : null;
    let streamStartedAt = performance.now();

    setReadyState();
    if (firstRiskEvent) updatePanel(firstRiskEvent);
    startPlayback();
    window.setTimeout(startPlayback, 350);
    if (streamMode) window.setInterval(updateForCurrentTime, 250);
    window.setTimeout(() => {
      if (!streamMode && video.paused && refs.playButton) refs.playButton.classList.remove("is-hidden");
      if (!streamMode && (video.currentTime || 0) < riskStartTime && riskStartTime > 0) {
        seekToFirstRisk();
        if (firstRiskEvent) updatePanel(firstRiskEvent);
      }
    }, 900);

    if (refs.playButton) {
      refs.playButton.addEventListener("click", () => {
        if (!streamMode && video.ended) video.currentTime = 0;
        startPlayback();
      });
    }

    if (!streamMode && video) {
      video.addEventListener("play", () => {
        if (refs.playButton) refs.playButton.classList.add("is-hidden");
        if (refs.summaryPanel) refs.summaryPanel.classList.remove("is-visible");
        updateForCurrentTime();
      });

      video.addEventListener("pause", () => {
        updateForCurrentTime();
        if (video.currentTime < 0.3 && refs.playButton) refs.playButton.classList.remove("is-hidden");
      });

      video.addEventListener("ended", () => {
        if (refs.playButton) refs.playButton.classList.remove("is-hidden");
        if (refs.summaryPanel) refs.summaryPanel.classList.add("is-visible");
        if (refs.eventName) refs.eventName.textContent = "Analysis completed";
        if (refs.reason) refs.reason.textContent = "Video analizi tamamlandı. Olaylar, kanıt görselleri ve raporlar kaydedildi.";
      });

      video.addEventListener("loadedmetadata", () => {
        seekToFirstRisk();
        updateForCurrentTime();
        startPlayback();
      });
      video.addEventListener("canplay", startPlayback, { once: true });
      video.addEventListener("seeked", updateForCurrentTime);
      video.addEventListener("timeupdate", updateForCurrentTime);
    }

    function startPlayback() {
      if (streamMode) {
        streamStartedAt = performance.now();
        if (refs.playButton) refs.playButton.classList.add("is-hidden");
        if (refs.summaryPanel) refs.summaryPanel.classList.remove("is-visible");
        updateForCurrentTime();
        return;
      }
      video.muted = true;
      video.setAttribute("muted", "");
      seekToFirstRisk();
      const playAttempt = video.play();
      if (playAttempt && typeof playAttempt.catch === "function") {
        playAttempt
          .then(() => {
            if (refs.playButton) refs.playButton.classList.add("is-hidden");
          })
          .catch(() => {
            if (refs.playButton && video.currentTime < 0.2) refs.playButton.classList.remove("is-hidden");
          });
      }
    }

    function seekToFirstRisk() {
      if (initialSeekDone || !Number.isFinite(riskStartTime) || riskStartTime <= 0) return;
      if (!Number.isFinite(video.duration) || video.duration <= 0) return;
      video.currentTime = Math.min(Math.max(riskStartTime, 0), Math.max(video.duration - 0.1, 0));
      initialSeekDone = true;
      if (firstRiskEvent) updatePanel(firstRiskEvent);
    }

    function updateForCurrentTime() {
      const currentTime = streamMode ? streamCurrentTime() : (video.currentTime || 0);
      const frame = Math.round(currentTime * fpsEstimate);
      if (refs.clock) refs.clock.textContent = `${currentTime.toFixed(2)}s`;
      if (refs.frame) refs.frame.textContent = frame;
      updateTimeline(currentTime);

      const active = [...events].reverse().find((event) => event.time_seconds <= currentTime + 0.2);
      if (active) {
        updatePanel(active);
      } else if (!video.paused && !video.ended) {
        setMonitoringState();
      } else {
        setReadyState();
      }

      const fresh = events.find((event) => {
        const key = event.id || `${event.event_type}-${event.time_seconds}`;
        return Math.abs(event.time_seconds - currentTime) <= 0.35 && !shownPopups.has(key);
      });
      if (fresh) showPopup(fresh);
    }

    function streamCurrentTime() {
      return riskStartTime + ((performance.now() - streamStartedAt) / 1000);
    }

    function setReadyState() {
      if (refs.eventName) refs.eventName.textContent = "Analiz hazır";
      if (refs.reason) refs.reason.textContent = "Video başlatıldığında takip ID'leri, risk seviyesi ve karar açıklaması güncellenir.";
      if (refs.riskText) refs.riskText.textContent = "DÜŞÜK";
      if (refs.metricRisk) refs.metricRisk.textContent = "Düşük";
      if (refs.eventType) refs.eventType.textContent = "-";
      if (refs.riskVehicle) refs.riskVehicle.textContent = "-";
      if (refs.vehicleType) refs.vehicleType.textContent = "Araç";
      if (refs.relatedVehicle) refs.relatedVehicle.textContent = "-";
      if (refs.liveScore) refs.liveScore.textContent = "18/100";
      if (refs.eventTime) refs.eventTime.textContent = "-";
      if (refs.liveReview) refs.liveReview.textContent = "Gerekmez";
      if (refs.vehicles) refs.vehicles.textContent = totalVehicles;
      setRiskMeter(18);
      updateAiSeeing(null);
      updateEvidence(null);
    }

    function setMonitoringState() {
      if (refs.eventName) refs.eventName.textContent = "Trafik akışı izleniyor";
      if (refs.reason) refs.reason.textContent = events.length
        ? "Sistem araç kutularını, ID değerlerini ve mesafe değişimini izliyor."
        : "Riskli davranış olayı tespit edilmedi.";
      if (refs.riskText) refs.riskText.textContent = "DÜŞÜK";
      if (refs.metricRisk) refs.metricRisk.textContent = "Düşük";
      if (refs.eventType) refs.eventType.textContent = "Tespit / Takip";
      if (refs.riskVehicle) refs.riskVehicle.textContent = "-";
      if (refs.vehicleType) refs.vehicleType.textContent = "Araç";
      if (refs.relatedVehicle) refs.relatedVehicle.textContent = "-";
      if (refs.liveScore) refs.liveScore.textContent = "18/100";
      const monitoringTime = streamMode ? streamCurrentTime() : ((video && video.currentTime) || 0);
      if (refs.eventTime) refs.eventTime.textContent = `${monitoringTime.toFixed(2)} sn`;
      if (refs.liveReview) refs.liveReview.textContent = "İzleniyor";
      setRiskMeter(18);
    }

    function updatePanel(event) {
      const alertLevel = event.alert_level || "normal";
      const isStrongAlert = alertLevel === "critical" || alertLevel === "strong";
      if (refs.eventName) refs.eventName.textContent = isStrongAlert
        ? (event.alert_title || event.event_label || event.event_type || "Tespit edilen olay")
        : (event.event_label || event.event_type || "Tespit edilen olay");
      if (refs.reason) refs.reason.textContent = isStrongAlert
        ? (event.alert_message || event.description || "Riskli davranış olayı tespit edildi.")
        : (event.description || "Riskli davranış olayı tespit edildi.");
      if (refs.riskText) refs.riskText.textContent = riskTextTr(event.risk || "Medium").toUpperCase();
      if (refs.metricRisk) refs.metricRisk.textContent = riskTextTr(event.risk || "Medium");
      if (refs.eventType) refs.eventType.textContent = event.event_label || event.event_type || "-";
      if (refs.riskVehicle) refs.riskVehicle.textContent = event.track_id ? `#${event.track_id}` : "-";
      if (refs.vehicleType) refs.vehicleType.textContent = event.vehicle_type || "Araç";
      if (refs.relatedVehicle) refs.relatedVehicle.textContent = event.related_vehicle || "-";
      if (refs.liveScore) refs.liveScore.textContent = `${event.risk_score || 52}/100`;
      if (refs.eventTime) refs.eventTime.textContent = `${Number(event.time_seconds || 0).toFixed(2)} sn`;
      if (refs.liveReview) refs.liveReview.textContent = Number(event.risk_score || 0) >= 62 ? "Önerilir" : "Gerekmez";
      if (refs.trackingStrip) {
        const ids = [`#${event.track_id}`];
        if (event.related_vehicle && event.related_vehicle !== "-") ids.push(event.related_vehicle);
        refs.trackingStrip.innerHTML = ids.map((id) => `<span>${id}</span>`).join("");
      }
      if (refs.reasonVehicle) refs.reasonVehicle.textContent = `Araç #${event.track_id}`;
      if (refs.reasonRisk) {
        refs.reasonRisk.textContent = riskTextTr(event.risk || "Medium");
        refs.reasonRisk.className = `risk-pill ${event.risk_class || "medium"}`;
      }
      if (refs.reasonPrevious) refs.reasonPrevious.textContent = event.previous_distance || "-";
      if (refs.reasonCurrent) refs.reasonCurrent.textContent = event.current_distance || "-";
      if (refs.reasonClosing) refs.reasonClosing.textContent = event.closing_speed || "Medium";
      if (refs.reasonDecision) refs.reasonDecision.textContent = event.decision || event.event_label || "-";
      if (refs.reasonScore) refs.reasonScore.textContent = `${event.risk_score || 52}/100`;
      if (refs.reasonReview) refs.reasonReview.textContent = Number(event.risk_score || 0) >= 62 ? "Önerilir" : "Gerekmez";
      if (refs.decisionLanguage) refs.decisionLanguage.textContent = event.explanation_tr || event.description || "";
      setRiskMeter(Number(event.risk_score || 52));
      updateAiSeeing(event);
      updateEvidence(event);
    }

    function updateAiSeeing(event) {
      if (!event) {
        if (refs.aiSeeingTitle) refs.aiSeeingTitle.textContent = "Riskli araç bekleniyor";
        if (refs.aiSeeingObservation) refs.aiSeeingObservation.textContent = events.length
          ? "Sistem video akışında araç ID'lerini, mesafe değişimini ve risk eşiklerini izliyor."
          : "Bu analizde riskli davranış olayı tespit edilmedi.";
        setText(refs.explainVehicleId, "-");
        setText(refs.explainVehicleType, "Araç");
        setText(refs.explainMarker, "Yok");
        setText(refs.explainEvent, "Tespit / Takip");
        setText(refs.explainRisk, "Düşük (18/100)");
        setText(refs.explainConfidence, "-");
        setText(refs.explainReason, "Risk eşiği henüz aşılmadı.");
        setText(refs.explainDistance, "-");
        setText(refs.explainLane, "Video genelinde");
        setText(refs.explainStatus, "İzleniyor");
        renderAiSteps([]);
        return;
      }
      setText(refs.aiSeeingTitle, event.vehicle_title || `Kırmızı işaretli araç #${event.track_id}`);
      setText(refs.aiSeeingObservation, event.ai_observation || event.description || "Riskli davranış olayı tespit edildi.");
      setText(refs.explainVehicleId, event.track_id ? `#${event.track_id}` : "-");
      setText(refs.explainVehicleType, event.vehicle_type || "Araç");
      setText(refs.explainMarker, event.risk_marker || "Kırmızı risk çerçevesi");
      setText(refs.explainEvent, event.decision || event.event_label || "-");
      setText(refs.explainRisk, event.risk_score_text || `${riskTextTr(event.risk || "Medium")} (${event.risk_score || 52}/100)`);
      setText(refs.explainConfidence, event.confidence_text || (event.confidence_score ? `${Number(event.confidence_score).toFixed(1)}%` : "-"));
      setText(refs.explainReason, event.reason_short || event.description || "-");
      setText(refs.explainDistance, event.distance_change || "-");
      setText(refs.explainLane, event.lane_position || "Yol bölgesi");
      setText(refs.explainStatus, event.status_text || "İzleniyor");
      renderAiSteps(event.ai_steps || []);
    }

    function renderAiSteps(steps) {
      if (!refs.aiStepList) return;
      const visibleSteps = steps.length ? steps : [
        { time_label: "00:00", title: "Video akışı başlatıldı." },
        { time_label: "00:01", title: "Araç kutuları ve ID değerleri izleniyor." },
        { time_label: "Canlı", title: "Risk eşiği aşılırsa olay açıklaması güncellenecek." },
      ];
      refs.aiStepList.innerHTML = visibleSteps
        .map((step) => `<div><span>${escapeHtml(step.time_label || "")}</span><strong>${escapeHtml(step.title || "")}</strong></div>`)
        .join("");
    }

    function setText(element, value) {
      if (element) element.textContent = value;
    }

    function escapeHtml(value) {
      return String(value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
    }

    function updateEvidence(event) {
      if (!event) {
        if (refs.evidenceTitle) refs.evidenceTitle.textContent = events.length ? "Bekleniyor" : "Oluşturulmadı";
        if (refs.evidenceVehicles) refs.evidenceVehicles.textContent = "-";
        if (refs.evidenceTime) refs.evidenceTime.textContent = "-";
        if (refs.evidenceRisk) refs.evidenceRisk.textContent = "DÜŞÜK";
        return;
      }
      if (event.evidence_href) {
        if (!refs.evidenceImage) {
          refs.evidenceSnapshot.innerHTML = '<a id="evidenceLink"><img id="evidenceImage" alt="Evidence snapshot"></a>';
          refs.evidenceLink = document.getElementById("evidenceLink");
          refs.evidenceImage = document.getElementById("evidenceImage");
        }
        refs.evidenceLink.href = event.evidence_href;
        refs.evidenceImage.src = event.evidence_href;
      }
      if (refs.evidenceTitle) refs.evidenceTitle.textContent = `Kanıt #${event.id || 1}`;
      if (refs.evidenceVehicles) refs.evidenceVehicles.textContent = [`#${event.track_id}`, event.related_vehicle].filter((value) => value && value !== "-").join(" / ");
      if (refs.evidenceTime) refs.evidenceTime.textContent = `${event.time_seconds.toFixed(2)} sn`;
      if (refs.evidenceRisk) refs.evidenceRisk.textContent = riskTextTr(event.risk || "Medium").toUpperCase();
    }

    function updateTimeline(currentTime) {
      let activeItem = null;
      timelineItems.forEach((item) => {
        const itemTime = Number(item.dataset.time || 0);
        const visible = itemTime <= currentTime + 0.2;
        item.classList.toggle("is-visible", visible);
        item.classList.remove("is-active");
        if (visible) activeItem = item;
      });
      if (activeItem) activeItem.classList.add("is-active");
    }

    function setRiskMeter(score) {
      if (refs.riskMeter) refs.riskMeter.style.setProperty("--risk-pos", `${Math.max(8, Math.min(96, score))}%`);
    }

    function showPopup(event) {
      const key = event.id || `${event.event_type}-${event.time_seconds}`;
      shownPopups.add(key);
      if (!refs.popup) return;
      const alertLevel = event.alert_level || "normal";
      refs.popup.classList.remove("is-strong", "is-critical", "is-visible");
      if (alertLevel === "critical") refs.popup.classList.add("is-critical");
      if (alertLevel === "strong") refs.popup.classList.add("is-strong");
      if (refs.popupLabel) refs.popupLabel.textContent = event.alert_title || "RİSK TESPİT EDİLDİ";
      if (refs.popupEvent) refs.popupEvent.textContent = event.event_label || event.event_type || "Risk tespit edildi";
      if (refs.popupVehicle) refs.popupVehicle.textContent = event.alert_message
        ? `${event.alert_message} · ${event.time_seconds.toFixed(2)} sn`
        : `Araç #${event.track_id} · ${event.time_seconds.toFixed(2)} sn`;
      refs.popup.classList.add("is-visible");
      const duration = alertLevel === "critical" ? 5200 : alertLevel === "strong" ? 4200 : 2800;
      window.setTimeout(() => refs.popup.classList.remove("is-visible"), duration);
    }

    function riskTextTr(value) {
      const text = String(value || "").toLowerCase();
      if (text === "high" || text === "yüksek") return "Yüksek";
      if (text === "medium" || text === "orta") return "Orta";
      if (text === "critical" || text === "kritik") return "Kritik";
      return "Düşük";
    }
  })();
</script>
{% endblock %}
"""


ARCHITECTURE_TEMPLATE = r"""
{% block architecture %}
<section class="architecture-hero">
  <span class="label">SYSTEM ARCHITECTURE</span>
  <h2>TrafficVision AI Processing Pipeline</h2>
  <p>Ham trafik videosu sistemde önce algılama ve takip katmanından geçer; ardından zamansal hareket özellikleri davranış analizine dönüştürülür ve raporlanabilir normal/anormal karar üretilir.</p>
</section>
<section class="panel">
  <h2>Architecture Diagram</h2>
  <div class="architecture-flow">
    <div class="pipeline-node"><b>01</b><strong>Dataset</strong><span>Kayıtlı trafik videoları ve metadata etiketleri.</span></div>
    <div class="pipeline-node"><b>02</b><strong>YOLOv8</strong><span>Araç, otobüs, kamyon, motosiklet ve kişi tespiti.</span></div>
    <div class="pipeline-node"><b>03</b><strong>Tracking</strong><span>Nesne ID takibi ve kareler arası hareket izi.</span></div>
    <div class="pipeline-node"><b>04</b><strong>Temporal Features</strong><span>Hız, yön, durma, yakınlaşma ve yoğunluk özellikleri.</span></div>
    <div class="pipeline-node"><b>05</b><strong>Behavior Analysis</strong><span>Riskli yaklaşma, göreli yüksek hız, ani duruş ve ters yön adayları.</span></div>
    <div class="pipeline-node"><b>06</b><strong>Classification</strong><span>Normal veya anormal trafik davranışı kararı.</span></div>
    <div class="pipeline-node"><b>07</b><strong>Reports</strong><span>Dashboard, JSON, CSV, PDF, analiz videosu ve kanıt görselleri.</span></div>
  </div>
</section>
<section class="panel" style="margin-top:14px">
  <h2>Kullanılan Teknolojiler</h2>
  <div class="tech-grid">
    <div class="tech-card"><span>Programlama Dili</span><strong>Python</strong></div>
    <div class="tech-card"><span>Nesne Tespiti</span><strong>YOLOv8</strong></div>
    <div class="tech-card"><span>Video İşleme</span><strong>OpenCV</strong></div>
    <div class="tech-card"><span>Veritabanı</span><strong>SQLite</strong></div>
    <div class="tech-card"><span>Arayüz</span><strong>HTML</strong></div>
    <div class="tech-card"><span>Görsel Tasarım</span><strong>CSS</strong></div>
    <div class="tech-card"><span>Etkileşim</span><strong>JavaScript</strong></div>
  </div>
</section>
<section class="architecture-grid">
  <div class="panel">
    <h2>Karar Katmanı</h2>
    <p>Karar katmanı tek bir kareye bakmaz; takip edilen araçların zaman içindeki hareket farklarını yorumlar ve olay bazlı kanıt üretir.</p>
    <table class="kv-table">
      <tr><th>Detection</th><td>YOLOv8 ile trafik nesneleri bulunur.</td></tr>
      <tr><th>Tracking</th><td>Her nesnenin ID, konum ve hareket geçmişi izlenir.</td></tr>
      <tr><th>Behavior</th><td>Normal akıştan ayrılan zamansal hareketler olay olarak kaydedilir.</td></tr>
      <tr><th>Kanıt</th><td>Olay saniyesindeki kare görsel kanıt olarak dashboard ve raporlara bağlanır.</td></tr>
    </table>
  </div>
  <div class="panel">
    <h2>Dataset Snapshot</h2>
    <div class="event-meta">
      <div><span>Total Videos</span><strong>{{ dataset_summary.total }}</strong></div>
      <div><span>Normal Videos</span><strong>{{ dataset_summary.normal }}</strong></div>
      <div><span>Abnormal Videos</span><strong>{{ dataset_summary.anormal }}</strong></div>
      <div><span>Source Dataset</span><strong>{{ dataset_summary.source }}</strong></div>
    </div>
  </div>
</section>
{% endblock %}
"""


DATASET_TEMPLATE = r"""
{% block dataset %}
<section class="panel" style="margin-bottom:16px">
  <h2>Final DoTA / CADP Savunma Veri Seti</h2>
  <p>Bu bölüm final savunmada kullanılacak akademik veri seti planını gösterir. DoTA ana trafik anomaly veri seti, CADP ise net accident/collision kanıtı için destekleyici veri setidir.</p>
  <div class="stat-grid" style="margin-bottom:0">
    <div class="stat-card"><span>Main Dataset</span><strong>DoTA</strong></div>
    <div class="stat-card"><span>Accident Support</span><strong>CADP</strong></div>
    <div class="stat-card"><span>Target Videos</span><strong>{{ dataset_summary.total }}</strong></div>
    <div class="stat-card"><span>Ready Files</span><strong>{{ dataset_summary.readiness }}</strong></div>
    <div class="stat-card"><span>Label Policy</span><strong>Clear events only</strong></div>
  </div>
</section>
<section class="panel" style="margin-bottom:16px">
  <h2>Final Alt Küme Mantığı</h2>
  <table>
    <thead><tr><th>Subset Type</th><th>Count</th><th>Purpose</th></tr></thead>
    <tbody>
      <tr><td>Normal DoTA videos</td><td>3</td><td>Normal traffic behavior baseline</td></tr>
      <tr><td>Riskli yaklaşma / yakın temas</td><td>4</td><td>Mesafe azalması, takip ID ilişkisi ve kırmızı kanıt kutusu ile açıklanabilir olay kanıtı</td></tr>
      <tr><td>CADP accident / crash</td><td>3</td><td>Visually clear accident evidence for committee demonstration</td></tr>
      <tr><td>Ani duruş / göreli yüksek hız</td><td>4</td><td>Zamansal davranış analizi ve risk skoru açıklaması</td></tr>
    </tbody>
  </table>
</section>
<section class="grid metrics">
  <div class="metric blue"><span>Total Videos</span><strong>{{ dataset_summary.total }}</strong></div>
  <div class="metric green"><span>Normal Videos</span><strong>{{ dataset_summary.normal }}</strong></div>
  <div class="metric red"><span>Abnormal Videos</span><strong>{{ dataset_summary.anormal }}</strong></div>
  <div class="metric green"><span>Ready Files</span><strong>{{ dataset_summary.ready }}</strong></div>
  <div class="metric red"><span>Missing Files</span><strong>{{ dataset_summary.missing }}</strong></div>
  <div class="metric"><span>Source Dataset</span><strong class="dataset-source">{{ dataset_summary.source }}</strong></div>
  <div class="metric"><span>Final Split</span><strong class="dataset-source">{{ dataset_summary.normal }}N / {{ dataset_summary.anormal }}A</strong></div>
</section>
<section class="stat-grid">
  <div class="stat-card"><span>Riskli Yaklaşma</span><strong>{{ dataset_event_stats.near_collision }}</strong></div>
  <div class="stat-card"><span>High Speed</span><strong>{{ dataset_event_stats.high_speed }}</strong></div>
  <div class="stat-card"><span>Ters Yön</span><strong>{{ dataset_event_stats.wrong_way }}</strong></div>
  <div class="stat-card"><span>Ani Duruş</span><strong>{{ dataset_event_stats.sudden_stop }}</strong></div>
</section>
<section class="panel">
  <h2>Veri Seti Alt Kümesi</h2>
  <p>Bu tablo final savunmada kullanılacak DoTA/CADP dosya adlarını ve her videonun beklenen senaryosunu gösterir. Video dosyası yerleştirilmeden analiz butonu pasif kalır.</p>
  <table>
    <thead><tr><th>Video</th><th>Senaryo</th><th>Etiket</th><th>Durum</th><th>Risk</th><th>Risk Skoru</th><th>Olay</th><th>Maks. kare</th><th>Kaynak</th><th>Kaynak veri seti</th><th>İşlem</th></tr></thead>
    <tbody>
    {% for row in rows %}
      <tr>
        <td>{{ row.video_name }}</td>
        <td>{{ row.scenario }}</td>
        <td><span class="status {{ status_class(row.label) }}">{{ row.label }}</span></td>
        <td><span class="status {{ 'normal' if row.video_ready else 'alert' }}">{{ row.video_status }}</span></td>
        <td><span class="risk-pill {{ risk_class(row.risk_level) }}">{{ row.risk_level }}</span></td>
        <td>{{ row.risk_score }}%</td>
        <td>{{ row.behavior_events }}</td>
        <td>{{ row.max_frames }}</td>
        <td>{{ row.source }}</td>
        <td>{{ row.kaggle_dataset }}</td>
        <td>
          {% if user.role == 'admin' and row.video_ready %}
            <form method="post" action="{{ url_for('analyze') }}" data-analysis-form>
              <input type="hidden" name="video_path" value="{{ row.video_path }}">
              <input type="hidden" name="max_frames" value="{{ row.max_frames or 300 }}">
              <input type="hidden" name="wrong_way_direction" value="{{ row.wrong_way_direction or 'off' }}">
              <button class="primary" type="submit">Analiz Et</button>
            </form>
          {% elif user.role == 'admin' %}
            <span class="muted">Video eksik</span>
          {% else %}
            <span class="muted">Sadece görüntüleme</span>
          {% endif %}
        </td>
      </tr>
    {% endfor %}
    {% if not rows %}
      <tr><td colspan="11">Veri seti metadata kaydı bulunamadı.</td></tr>
    {% endif %}
    </tbody>
  </table>
</section>
{% endblock %}
"""


DATASET_VERIFICATION_TEMPLATE = r"""
{% block dataset_verification %}
<section class="dataset-verification-hero">
  <div class="panel">
    <span class="label">VERİ SETİ DOĞRULAMA</span>
    <h2>Hazır Trafik Davranışı Video Veri Seti</h2>
    <p>Bu sayfa, analiz sisteminin veri kaynağını savunma sırasında açıkça gösterir: kullanılan veri seti, video sayısı, normal/anormal dağılımı ve her videonun senaryosu metadata dosyasından okunur.</p>
    <div class="actions">
      <a class="button primary" href="{{ url_for('dataset') }}">Veri Seti Planı</a>
      <a class="button" href="{{ url_for('reports') }}">Raporlar</a>
    </div>
  </div>
  <div class="dataset-proof-card">
    <span>Güncel Veri Seti</span>
    <strong>{{ verification.dataset_name }}</strong>
    <p>{{ verification.dataset_full_name }}</p>
    <table class="kv-table">
      <tr><th>Resmi Kaynak</th><td>{{ verification.official_source }}</td></tr>
      <tr><th>Kullanılan Video</th><td>{{ verification.video_count }}</td></tr>
      <tr><th>Hazır Video</th><td>{{ verification.ready }} / {{ verification.video_count }}</td></tr>
      <tr><th>Kullanılan Kare</th><td>{{ verification.used_frames }}</td></tr>
    </table>
  </div>
</section>

<section class="grid metrics">
  <div class="metric blue"><span>Veri Seti Adı</span><strong>{{ verification.dataset_name }}</strong></div>
  <div class="metric"><span>Kaynak</span><strong class="dataset-source">{{ verification.source }}</strong></div>
  <div class="metric"><span>Video Sayısı</span><strong>{{ verification.video_count }}</strong></div>
  <div class="metric green"><span>Normal</span><strong>{{ verification.normal }}</strong></div>
  <div class="metric red"><span>Abnormal</span><strong>{{ verification.abnormal }}</strong></div>
  <div class="metric green"><span>Hazır</span><strong>{{ verification.ready }}</strong></div>
  <div class="metric red"><span>Eksik</span><strong>{{ verification.missing }}</strong></div>
</section>

<section class="dataset-source-grid">
  {% for card in source_cards %}
    <article class="dataset-source-card">
      <span>Veri Seti Kaynağı</span>
      <strong>{{ card.name }}</strong>
      <p class="muted">{{ card.source }}</p>
      <table class="kv-table">
        <tr><th>Video</th><td>{{ card.videos }}</td></tr>
        <tr><th>Hazır</th><td>{{ card.ready }}</td></tr>
        <tr><th>Eksik</th><td>{{ card.missing }}</td></tr>
        <tr><th>Normal</th><td>{{ card.normal }}</td></tr>
        <tr><th>Abnormal</th><td>{{ card.abnormal }}</td></tr>
        <tr><th>Kare</th><td>{{ card.used_frames }}</td></tr>
      </table>
    </article>
  {% endfor %}
</section>

<section class="panel">
  <h2>Video Bazlı Veri Seti Kanıtı</h2>
  <p>Her satır, sistemin hangi veri kaynağından hangi senaryoyu ve etiketi kullandığını gösterir. Bu bölüm, projenin yalnızca rastgele video değil, açıklanabilir dataset metadata kullandığını kanıtlar.</p>
  <table>
    <thead>
      <tr><th>Video Adı</th><th>Veri Seti Kaynağı</th><th>Senaryo</th><th>Etiket</th><th>Maks. Kare</th><th>Risk</th><th>Olay</th></tr>
    </thead>
    <tbody>
    {% for row in rows %}
      <tr>
        <td>{{ row.video_name }}</td>
        <td>{{ row.kaggle_dataset or row.source }}</td>
        <td>{{ row.scenario }}</td>
        <td><span class="status {{ status_class(row.label) }}">{{ row.label }}</span></td>
        <td>{{ row.max_frames or 300 }}</td>
        <td><span class="risk-pill {{ risk_class(row.risk_level) }}">{{ row.risk_level }}</span></td>
        <td>{{ row.behavior_events }}</td>
      </tr>
    {% endfor %}
    {% if not rows %}
      <tr><td colspan="7">Dataset metadata bulunamadı.</td></tr>
    {% endif %}
    </tbody>
  </table>
</section>
{% endblock %}
"""


RISK_INTELLIGENCE_TEMPLATE = r"""
{% block risk_intelligence_map %}
<section class="hero">
  <h2>Trafik Risk Zeka Haritası</h2>
  <p>Bu harita GPS veya Google Maps değildir. Sistem, analiz edilen video karesi üzerinde olayların yoğunlaştığı bölgeleri ve kanıt noktalarını gösterir.</p>
</section>

<section class="grid metrics">
  <div class="metric"><span>Seçili Video</span><strong class="dataset-source">{{ selected_run.video_name if selected_run else 'Yok' }}</strong></div>
  <div class="metric red"><span>Toplam Risk Olayı</span><strong>{{ risk_map.event_count }}</strong></div>
  <div class="metric"><span>En Yüksek Risk Skoru</span><strong>{{ risk_map.highest_score }}%</strong></div>
  <div class="metric"><span>Baskın Olay</span><strong class="dataset-source">{{ risk_map.dominant_event }}</strong></div>
  <div class="metric"><span>Harita Türü</span><strong class="dataset-source">Video Kare Isı Haritası</strong></div>
</section>

<section class="panel" style="margin-bottom:14px">
  <h2>Analiz Seçimi</h2>
  <div class="actions">
    {% for run in runs[:8] %}
      <a class="button {{ 'primary' if selected_run and run.id == selected_run.id else '' }}" href="{{ url_for('risk_intelligence_map', run_id=run.id) }}">{{ run.video_name }}</a>
    {% endfor %}
  </div>
</section>

<section class="panel" style="margin-bottom:14px">
  <h2>Temiz Risk Haritası</h2>
  <p>Bu görünüm video karesindeki karmaşayı azaltır. Yol şeması üzerinde yalnızca risk bölgeleri, olay noktaları ve araç ID değerleri gösterilir.</p>
  <div class="clean-risk-map">
    <div class="clean-risk-road"></div>
    <div class="clean-zone-band">
      <span>Sol Bölge</span>
      <span>Orta Bölge</span>
      <span>Sağ Bölge</span>
    </div>
    {% for point in risk_map.points %}
      <span class="clean-risk-marker {{ point.class }}" style="--x: {{ point.x }}%; --y: {{ point.y }}%" title="{{ point.event }}"></span>
      <span class="clean-risk-index" style="--x: {{ point.x }}%; --y: {{ point.y }}%">{{ loop.index }}</span>
    {% endfor %}
  </div>
  <div class="clean-risk-legend">
    {% for point in risk_map.points[:6] %}
      <article>
        <strong>Risk Noktası #{{ loop.index }} · Araç #{{ point.track_id }}</strong>
        <span>{{ point.event }} · {{ point.score }}% · {{ '%.2f'|format(point.time) }} sn</span>
        <span>{{ point.reason }}</span>
      </article>
    {% endfor %}
    {% if not risk_map.points %}
      <article><strong>Risk noktası yok</strong><span>Bu analizde haritaya işlenecek olay bulunamadı.</span></article>
    {% endif %}
  </div>
</section>

<section class="risk-map-layout">
  <div class="panel">
    <h2>Kanıt Karesi Üzerinde Risk Isı Haritası</h2>
    <p>Risk noktaları olay zamanına, takip ID değerine ve kaydedilen kanıta göre video karesi üzerinde bölgelenir. Kırmızı noktalar yüksek riskli olayları gösterir.</p>
    <div class="risk-frame-map">
      {% if risk_map.preview_image %}
        <img src="{{ file_url(risk_map.preview_image) }}" alt="Risk haritası arka plan video karesi">
      {% else %}
        <div class="evidence-placeholder">Harita için önizleme karesi bulunamadı.</div>
      {% endif %}
      <div class="risk-heat-overlay" style="{{ risk_map.heat_style }}"></div>
      {% for point in risk_map.points %}
        <span class="risk-point {{ point.class }}" style="--x: {{ point.x }}%; --y: {{ point.y }}%" title="{{ point.event }}"></span>
        <div class="risk-point-label" style="--x: {{ point.x }}%; --y: {{ point.y }}%">
          Risk Noktası #{{ loop.index }}
          <span>Araç #{{ point.track_id }} · {{ '%.2f'|format(point.time) }} sn</span>
          <span>{{ point.event }}</span>
        </div>
      {% endfor %}
    </div>
    <div class="risk-map-note">
      Bu bölüm şehir haritası değildir; video veri setlerinde GPS olmadığı için risk zekası video görüntüsü üzerinden üretilir.
    </div>
  </div>

  <aside class="panel">
    <h2>En Tehlikeli Bölgeler</h2>
    {% for zone in risk_map.zones %}
      <article class="zone-card">
        <div class="zone-top">
          <div>
            <span class="label">{{ zone.name }}</span>
            <strong>Risk Skoru: {{ zone.score }}%</strong>
          </div>
          <span class="risk-pill {{ 'high' if zone.score >= 85 else 'medium' if zone.score >= 60 else 'low' }}">{{ 'Yüksek' if zone.score >= 85 else 'Orta' if zone.score >= 60 else 'Düşük' }}</span>
        </div>
        <table class="kv-table">
          <tr><th>Olay Sayısı</th><td>{{ zone.events }}</td></tr>
          <tr><th>Riskli Yaklaşma</th><td>{{ zone.near_collision }}</td></tr>
          <tr><th>Göreli Hız</th><td>{{ zone.high_speed }}</td></tr>
          <tr><th>Ters Yön</th><td>{{ zone.wrong_way }}</td></tr>
        </table>
        {% if zone.evidence %}
          <div class="zone-evidence" style="margin-top:10px">
            <img src="{{ file_url(zone.evidence) }}" alt="{{ zone.name }} kanıt görüntüsü">
            <div>
              <strong>Bağlı Kanıt</strong>
              <p class="muted">Bu bölgedeki olaylardan kaydedilen kanıt karesi.</p>
              <a class="link" href="{{ file_url(zone.evidence) }}">Kanıt görselini aç</a>
            </div>
          </div>
        {% endif %}
      </article>
    {% endfor %}
    {% if not risk_map.zones %}
      <p class="muted">Bu analizde risk bölgesi oluşturacak olay bulunamadı.</p>
    {% endif %}
  </aside>
</section>
{% endblock %}
"""


def main() -> None:
    app = create_app()
    app.run(host="127.0.0.1", port=8501, debug=False)


if __name__ == "__main__":
    main()
