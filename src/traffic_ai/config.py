from dataclasses import dataclass
from pathlib import Path


ALLOWED_CLASS_NAMES = {"car", "bus", "truck", "motorcycle", "bicycle", "person"}


@dataclass(frozen=True)
class AnalyzerConfig:
    model_path: str = "yolov8n.pt"
    confidence: float = 0.35
    min_detection_area_ratio: float = 0.0002
    max_detection_area_ratio: float = 0.70
    iou_threshold: float = 0.30
    tracker_center_distance_px: float = 85.0
    min_track_hits: int = 3
    max_missing_frames: int = 25
    min_count_confidence: float = 0.35
    min_count_track_hits: int = 4
    crossing_margin_px: float = 4.0
    stopped_speed_px: float = 1.5
    stopped_min_frames: int = 30
    stopped_prior_motion_px: float = 28.0
    high_speed_min_px: float = 10.0
    high_speed_ratio: float = 2.4
    high_speed_min_frames: int = 2
    high_speed_window_frames: int = 6
    high_speed_window_min_px: float = 65.0
    risky_approach_min_distance_px: float = 32.0
    risky_approach_box_ratio: float = 0.35
    risky_approach_closing_px: float = 28.0
    risky_approach_window_frames: int = 8
    risky_approach_min_track_hits: int = 6
    collision_overlap_min_iou: float = 0.08
    collision_overlap_min_area_ratio: float = 0.20
    collision_overlap_min_track_hits: int = 3
    collision_overlap_min_motion_px: float = 10.0
    collision_overlap_motion_window_frames: int = 6
    event_display_seconds: float = 2.0
    wrong_way_direction: str = "off"
    wrong_way_min_displacement: float = 45.0
    wrong_way_split_x_ratio: float = 0.50
    output_dir: Path = Path("outputs")
    report_dir: Path = Path("reports")
