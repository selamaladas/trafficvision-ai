from dataclasses import dataclass, field
from typing import Dict, List, Tuple


BBox = Tuple[float, float, float, float]
Point = Tuple[float, float]


@dataclass
class Detection:
    bbox: BBox
    class_name: str
    confidence: float


@dataclass
class Track:
    track_id: int
    bbox: BBox
    class_name: str
    confidence: float
    last_seen_frame: int
    missing_frames: int = 0
    first_seen_frame: int = 0
    hits: int = 1
    positions: List[Point] = field(default_factory=list)

    @property
    def center(self) -> Point:
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)


@dataclass
class TrafficEvent:
    event_type: str
    track_id: int
    class_name: str
    frame_index: int
    time_seconds: float
    description: str
    risk_level: str = "Medium"
    confidence_score: float = 78.0
    risk_score: int = 58
    evidence_image: str = ""


@dataclass
class TrafficSnapshot:
    frame_index: int
    time_seconds: float
    active_tracks: int
    congestion_level: str
    counts: Dict[str, int]
    average_speed_px_per_frame: float


@dataclass
class AnalysisResult:
    video_name: str
    duration_seconds: float
    fps: float
    total_frames: int
    processed_frames: int
    counts: Dict[str, int]
    total_count: int
    congestion_level: str
    average_processing_fps: float
    events: List[TrafficEvent]
    snapshots: List[TrafficSnapshot]
    output_video: str
    json_report: str
    csv_report: str
    pdf_report: str
    html_report: str
    preview_image: str
