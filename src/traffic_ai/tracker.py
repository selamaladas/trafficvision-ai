from typing import Dict, Iterable, List, Set

from traffic_ai.geometry import euclidean
from traffic_ai.geometry import iou
from traffic_ai.types import Detection, Track


class SimpleIoUTracker:
    """Dependency-free tracker with IoU and center-distance matching."""

    def __init__(
        self,
        iou_threshold: float,
        max_missing_frames: int,
        center_distance_threshold: float = 85.0,
        min_hits: int = 3,
    ) -> None:
        self.iou_threshold = iou_threshold
        self.max_missing_frames = max_missing_frames
        self.center_distance_threshold = center_distance_threshold
        self.min_hits = min_hits
        self.next_id = 1
        self.tracks: Dict[int, Track] = {}

    def update(self, detections: Iterable[Detection], frame_index: int) -> List[Track]:
        detections = list(detections)
        matched_detection_indexes: Set[int] = set()
        matched_track_ids: Set[int] = set()

        candidates = []
        for track_id, track in self.tracks.items():
            for detection_index, detection in enumerate(detections):
                if track.class_name != detection.class_name:
                    continue
                overlap = iou(track.bbox, detection.bbox)
                center_distance = euclidean(track.center, self._detection_center(detection))
                distance_score = max(0.0, 1.0 - (center_distance / max(self.center_distance_threshold, 1.0)))
                if overlap < self.iou_threshold and center_distance > self.center_distance_threshold:
                    continue
                score = (overlap * 0.70) + (distance_score * 0.30)
                candidates.append((score, track_id, detection_index))

        candidates.sort(reverse=True, key=lambda item: item[0])

        for score, track_id, detection_index in candidates:
            if track_id in matched_track_ids or detection_index in matched_detection_indexes:
                continue

            detection = detections[detection_index]
            track = self.tracks[track_id]
            track.bbox = detection.bbox
            track.confidence = detection.confidence
            track.last_seen_frame = frame_index
            track.missing_frames = 0
            track.hits += 1
            track.positions.append(track.center)
            matched_track_ids.add(track_id)
            matched_detection_indexes.add(detection_index)

        for detection_index, detection in enumerate(detections):
            if detection_index in matched_detection_indexes:
                continue
            track = Track(
                track_id=self.next_id,
                bbox=detection.bbox,
                class_name=detection.class_name,
                confidence=detection.confidence,
                last_seen_frame=frame_index,
                first_seen_frame=frame_index,
            )
            track.positions.append(track.center)
            self.tracks[self.next_id] = track
            matched_track_ids.add(self.next_id)
            self.next_id += 1

        for track_id, track in list(self.tracks.items()):
            if track_id not in matched_track_ids:
                track.missing_frames += 1
            if track.missing_frames > self.max_missing_frames:
                del self.tracks[track_id]

        return [
            track
            for track in self.tracks.values()
            if track.missing_frames == 0 and track.hits >= self.min_hits
        ]

    @staticmethod
    def _detection_center(detection: Detection) -> tuple[float, float]:
        x1, y1, x2, y2 = detection.bbox
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)
