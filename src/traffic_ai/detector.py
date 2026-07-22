from typing import List

import numpy as np

from traffic_ai.config import ALLOWED_CLASS_NAMES
from traffic_ai.geometry import euclidean, iou
from traffic_ai.types import Detection


class YOLODetector:
    def __init__(
        self,
        model_path: str,
        confidence: float,
        min_area_ratio: float = 0.0,
        max_area_ratio: float = 1.0,
    ) -> None:
        try:
            from ultralytics import YOLO
        except ImportError as exc:
            raise RuntimeError(
                "ultralytics is not installed. Run: pip install -r requirements.txt"
            ) from exc

        self.model = YOLO(model_path)
        self.confidence = confidence
        self.min_area_ratio = min_area_ratio
        self.max_area_ratio = max_area_ratio
        names = self.model.names
        self.allowed_class_ids = {
            class_id
            for class_id, class_name in names.items()
            if class_name in ALLOWED_CLASS_NAMES
        }
        self.class_names = names

    def detect(self, frame: np.ndarray) -> List[Detection]:
        results = self.model.predict(frame, conf=self.confidence, verbose=False)
        detections: List[Detection] = []
        if not results:
            return detections

        boxes = results[0].boxes
        if boxes is None:
            return detections

        for box in boxes:
            class_id = int(box.cls[0].item())
            if class_id not in self.allowed_class_ids:
                continue
            confidence = float(box.conf[0].item())
            if confidence < self.confidence:
                continue
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            area_ratio = self._area_ratio((float(x1), float(y1), float(x2), float(y2)), frame)
            if area_ratio < self.min_area_ratio or area_ratio > self.max_area_ratio:
                continue
            detections.append(
                Detection(
                    bbox=(float(x1), float(y1), float(x2), float(y2)),
                    class_name=str(self.class_names[class_id]),
                    confidence=confidence,
                )
            )
        return self._deduplicate_overlapping_detections(detections)

    @staticmethod
    def _area_ratio(bbox: tuple[float, float, float, float], frame: np.ndarray) -> float:
        x1, y1, x2, y2 = bbox
        frame_area = max(float(frame.shape[0] * frame.shape[1]), 1.0)
        box_area = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        return box_area / frame_area

    @classmethod
    def _deduplicate_overlapping_detections(cls, detections: List[Detection]) -> List[Detection]:
        kept: List[Detection] = []
        for detection in sorted(detections, key=lambda item: item.confidence, reverse=True):
            if any(cls._looks_like_same_object(detection, existing) for existing in kept):
                continue
            kept.append(detection)
        return kept

    @classmethod
    def _looks_like_same_object(cls, first: Detection, second: Detection) -> bool:
        overlap_ratio = cls._overlap_ratio(first.bbox, second.bbox)
        iou_value = iou(first.bbox, second.bbox)
        center_distance = euclidean(cls._center(first.bbox), cls._center(second.bbox))
        average_diagonal = (cls._diagonal(first.bbox) + cls._diagonal(second.bbox)) / 2.0
        return (
            iou_value >= 0.88
            or (
                overlap_ratio >= 0.92
                and center_distance <= max(8.0, average_diagonal * 0.18)
            )
        )

    @staticmethod
    def _overlap_ratio(
        first: tuple[float, float, float, float],
        second: tuple[float, float, float, float],
    ) -> float:
        ax1, ay1, ax2, ay2 = first
        bx1, by1, bx2, by2 = second
        inter_x1 = max(ax1, bx1)
        inter_y1 = max(ay1, by1)
        inter_x2 = min(ax2, bx2)
        inter_y2 = min(ay2, by2)
        inter_area = max(0.0, inter_x2 - inter_x1) * max(0.0, inter_y2 - inter_y1)
        area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
        area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
        return inter_area / max(min(area_a, area_b), 1.0)

    @staticmethod
    def _center(bbox: tuple[float, float, float, float]) -> tuple[float, float]:
        x1, y1, x2, y2 = bbox
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

    @staticmethod
    def _diagonal(bbox: tuple[float, float, float, float]) -> float:
        x1, y1, x2, y2 = bbox
        return euclidean((x1, y1), (x2, y2))
