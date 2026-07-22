import time
from pathlib import Path
import shutil
from typing import Optional

import cv2

from traffic_ai.anomaly import AnomalyDetector
from traffic_ai.config import AnalyzerConfig
from traffic_ai.congestion import CongestionAnalyzer
from traffic_ai.counter import LineCounter
from traffic_ai.detector import YOLODetector
from traffic_ai.drawing import draw_evidence_frame, draw_frame
from traffic_ai.geometry import euclidean
from traffic_ai.reports import save_csv_report, save_html_report, save_json_report, save_pdf_report
from traffic_ai.tracker import SimpleIoUTracker
from traffic_ai.types import AnalysisResult, Point, Track, TrafficEvent, TrafficSnapshot


class TrafficVideoAnalyzer:
    def __init__(self, config: Optional[AnalyzerConfig] = None) -> None:
        # Savunma notu: Bu sınıf projenin ana video analiz motorudur.
        # YOLO burada sadece ilk tespit katmanıdır; karar tracking + davranış analizinden sonra üretilir.
        self.config = config or AnalyzerConfig()
        self.detector = YOLODetector(
            self.config.model_path,
            self.config.confidence,
            self.config.min_detection_area_ratio,
            self.config.max_detection_area_ratio,
        )

    def analyze(
        self,
        video_path: str | Path,
        line_y: Optional[int] = None,
        max_frames: Optional[int] = None,
    ) -> AnalysisResult:
        video_path = Path(video_path)
        if not video_path.exists():
            raise FileNotFoundError(f"Video not found: {video_path}")

        # OpenCV videoyu kare kare okumak için kullanılır.
        # FPS, genişlik ve yükseklik daha sonra zaman hesabı, çizim ve rapor için gerekir.
        capture = cv2.VideoCapture(str(video_path))
        if not capture.isOpened():
            raise RuntimeError(f"Could not open video: {video_path}")

        fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        duration_seconds = total_frames / max(fps, 1.0)

        # Sayım çizgisi ve çıktı dosyaları burada hazırlanır.
        # Komisyona: Analiz sadece ekranda gösterilmez; video, JSON, CSV, PDF ve HTML rapor olarak kaydedilir.
        count_line = self._build_count_line(width, height, line_y)
        output_video = self.config.output_dir / f"{video_path.stem}_analyzed.mp4"
        preview_image = self.config.output_dir / f"{video_path.stem}_preview.jpg"
        evidence_dir = self.config.output_dir / f"{video_path.stem}_events"
        json_report = self.config.report_dir / f"{video_path.stem}_report.json"
        csv_report = self.config.report_dir / f"{video_path.stem}_report.csv"
        pdf_report = self.config.report_dir / f"{video_path.stem}_report.pdf"
        html_report = self.config.report_dir / f"{video_path.stem}_dashboard.html"
        self.config.output_dir.mkdir(parents=True, exist_ok=True)
        if evidence_dir.exists():
            shutil.rmtree(evidence_dir)

        writer = cv2.VideoWriter(
            str(output_video),
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps,
            (width, height),
        )
        if not writer.isOpened():
            raise RuntimeError(f"Could not create output video: {output_video}")

        # Tracker aynı araca kareler boyunca aynı ID vermek için kullanılır.
        # Bu ID geçmişi olmadan hız, durma, yön veya yaklaşma analizi yapılamaz.
        tracker = SimpleIoUTracker(
            self.config.iou_threshold,
            self.config.max_missing_frames,
            self.config.tracker_center_distance_px,
            self.config.min_track_hits,
        )
        # Counter, sanal çizgiyi geçen araçları bir kez sayar.
        # CongestionAnalyzer ise aktif takip sayısı ve hareket hızından trafik yoğunluğu üretir.
        counter = LineCounter(
            count_line,
            self.config.min_count_confidence,
            self.config.min_count_track_hits,
            self.config.crossing_margin_px,
        )
        congestion = CongestionAnalyzer()
        # AnomalyDetector davranış analiz katmanıdır.
        # Ani duruş, göreli hız, riskli yaklaşma, çarpışma/temas adayı ve ters yön kontrolleri burada yapılır.
        anomaly = AnomalyDetector(
            self.config.stopped_speed_px,
            self.config.stopped_min_frames,
            self.config.stopped_prior_motion_px,
            self.config.high_speed_min_px,
            self.config.high_speed_ratio,
            self.config.high_speed_min_frames,
            self.config.high_speed_window_frames,
            self.config.high_speed_window_min_px,
            self.config.risky_approach_min_distance_px,
            self.config.risky_approach_box_ratio,
            self.config.risky_approach_closing_px,
            self.config.risky_approach_window_frames,
            self.config.risky_approach_min_track_hits,
            self.config.collision_overlap_min_iou,
            self.config.collision_overlap_min_area_ratio,
            self.config.collision_overlap_min_track_hits,
            self.config.collision_overlap_min_motion_px,
            self.config.collision_overlap_motion_window_frames,
            self.config.wrong_way_direction,
            self.config.wrong_way_min_displacement,
            width,
            self.config.wrong_way_split_x_ratio,
        )

        events: list[TrafficEvent] = []
        snapshots: list[TrafficSnapshot] = []
        snapshot_interval = max(int(round(fps)), 1)
        event_display_frames = max(1, int(round(fps * self.config.event_display_seconds)))
        preview_frame_index = min(max(snapshot_interval * 2, 1), max((max_frames or total_frames) - 1, 0))
        preview_saved = False
        last_annotated = None
        frame_index = 0
        processed_frames = 0
        start_time = time.perf_counter()
        latest_congestion = "Unknown"

        while True:
            # max_frames savunma/demo için kullanılır: uzun videonun sadece ilk N karesi analiz edilebilir.
            if max_frames is not None and processed_frames >= max_frames:
                break

            success, frame = capture.read()
            if not success:
                break

            # 1) YOLO tespiti, 2) ID takibi, 3) sayım, 4) yoğunluk, 5) davranış olayı analizi.
            # Kırmızı uyarılar doğrudan YOLO'dan değil, new_events listesinden gelir.
            detections = self.detector.detect(frame)
            tracks = tracker.update(detections, frame_index)
            counts = counter.update(tracks)
            latest_congestion = congestion.update(tracks)
            new_events = anomaly.update(tracks, frame_index, fps)
            events.extend(new_events)
            if new_events:
                # Kanıt karesi olay anındaki frame'den üretilir; raporda "kanıt" olarak gösterilir.
                self._save_event_evidence(evidence_dir, video_path.stem, new_events, frame, tracks)

            if frame_index % snapshot_interval == 0 or frame_index == total_frames - 1:
                # Snapshot, raporda zaman çizelgesi göstermek için her yaklaşık 1 saniyede alınan özet kayıttır.
                snapshots.append(
                    TrafficSnapshot(
                        frame_index=frame_index,
                        time_seconds=frame_index / max(fps, 1.0),
                        active_tracks=len(tracks),
                        congestion_level=latest_congestion,
                        counts=dict(counts),
                        average_speed_px_per_frame=self._average_track_speed(tracks),
                    )
                )

            visible_events = self._visible_events(events, frame_index, event_display_frames)
            # Sadece yakın zamandaki olaylar çizilir; eski olay kırmızı kutu olarak videoda kalmasın diye filtrelenir.
            annotated = draw_frame(frame, tracks, count_line, counts, latest_congestion, visible_events[-3:])
            writer.write(annotated)
            if new_events:
                # Olay anı sunumda kaçmasın diye aynı işaretli kare birkaç saniye videoya eklenir.
                for _ in range(max(1, int(round(fps * 2.0)))):
                    writer.write(annotated)
            last_annotated = annotated
            if not preview_saved and frame_index >= preview_frame_index:
                cv2.imwrite(str(preview_image), annotated)
                preview_saved = True

            frame_index += 1
            processed_frames += 1

        elapsed = max(time.perf_counter() - start_time, 0.001)
        average_processing_fps = processed_frames / elapsed

        capture.release()
        writer.release()
        if not preview_saved and last_annotated is not None:
            cv2.imwrite(str(preview_image), last_annotated)

        counts = dict(counter.counts)
        # Aynı analiz sonucu farklı formatlara dönüştürülür.
        # JSON teknik veri, CSV tablo, PDF kısa rapor, HTML ise komisyon için görsel dashboard sağlar.
        save_json_report(
            json_report,
            video_path.name,
            str(video_path),
            duration_seconds,
            fps,
            total_frames,
            processed_frames,
            counts,
            latest_congestion,
            average_processing_fps,
            events,
            snapshots,
            str(output_video),
            str(html_report),
            str(pdf_report),
            str(preview_image),
        )
        save_csv_report(csv_report, counts, events)
        save_pdf_report(
            pdf_report,
            video_path.name,
            str(video_path),
            duration_seconds,
            processed_frames,
            counts,
            latest_congestion,
            events,
            str(output_video),
            str(html_report),
            str(json_report),
            str(csv_report),
        )
        save_html_report(
            html_report,
            video_path.name,
            str(video_path),
            duration_seconds,
            fps,
            total_frames,
            processed_frames,
            counts,
            latest_congestion,
            average_processing_fps,
            events,
            snapshots,
            str(output_video),
            str(json_report),
            str(csv_report),
            str(preview_image),
        )

        return AnalysisResult(
            video_name=video_path.name,
            duration_seconds=duration_seconds,
            fps=fps,
            total_frames=total_frames,
            processed_frames=processed_frames,
            counts=counts,
            total_count=sum(counts.values()),
            congestion_level=latest_congestion,
            average_processing_fps=average_processing_fps,
            events=events,
            snapshots=snapshots,
            output_video=str(output_video),
            json_report=str(json_report),
            csv_report=str(csv_report),
            pdf_report=str(pdf_report),
            html_report=str(html_report),
            preview_image=str(preview_image),
        )

    @staticmethod
    def _build_count_line(width: int, height: int, line_y: Optional[int]) -> tuple[Point, Point]:
        # line_y verilmezse çizgi görüntünün %62 seviyesine konur; kullanıcı isterse web/CLI üzerinden değiştirir.
        y = float(line_y if line_y is not None else int(height * 0.62))
        return (0.0, y), (float(width), y)

    @staticmethod
    def _average_track_speed(tracks: list[Track]) -> float:
        # Gerçek km/h değil; kamera kalibrasyonu olmadığı için piksel/kare cinsinden göreli hareket ortalamasıdır.
        speeds = [
            euclidean(track.positions[-2], track.positions[-1])
            for track in tracks
            if len(track.positions) >= 2
        ]
        if not speeds:
            return 0.0
        return sum(speeds) / len(speeds)

    @staticmethod
    def _visible_events(
        events: list[TrafficEvent],
        frame_index: int,
        display_frames: int,
    ) -> list[TrafficEvent]:
        # Eski olayları çizimden düşürür; böylece risk bitmişse araç sürekli kırmızı kalmaz.
        return [
            event
            for event in events
            if 0 <= frame_index - event.frame_index <= display_frames
        ]

    @staticmethod
    def _save_event_evidence(
        evidence_dir: Path,
        video_stem: str,
        events: list[TrafficEvent],
        frame,
        tracks: list[Track],
    ) -> None:
        # Her olay için ayrı kanıt görseli kaydedilir.
        # event.evidence_image daha sonra HTML/PDF/CSV/Database tarafında bu dosyaya link verir.
        evidence_dir.mkdir(parents=True, exist_ok=True)
        for event in events:
            event_slug = "".join(
                char.lower() if char.isalnum() else "_"
                for char in event.event_type
            ).strip("_")
            evidence_path = evidence_dir / (
                f"{video_stem}_{event_slug}_id{event.track_id}_frame{event.frame_index}.jpg"
            )
            evidence_frame = draw_evidence_frame(frame, tracks, event)
            cv2.imwrite(str(evidence_path), evidence_frame)
            event.evidence_image = str(evidence_path)
