from collections import defaultdict
from typing import Dict, Set, Tuple

from traffic_ai.geometry import signed_line_distance
from traffic_ai.types import Point, Track


class LineCounter:
    def __init__(
        self,
        line: Tuple[Point, Point],
        min_confidence: float = 0.35,
        min_track_hits: int = 4,
        crossing_margin_px: float = 4.0,
    ) -> None:
        self.line = line
        self.min_confidence = min_confidence
        self.min_track_hits = min_track_hits
        self.crossing_margin_px = crossing_margin_px
        self.counted_ids: Set[int] = set()
        self.counts: Dict[str, int] = defaultdict(int)

    def update(self, tracks: list[Track]) -> Dict[str, int]:
        for track in tracks:
            if track.track_id in self.counted_ids or len(track.positions) < 2:
                continue
            if track.confidence < self.min_confidence or track.hits < self.min_track_hits:
                continue

            previous_point = track.positions[-2]
            current_point = track.positions[-1]
            previous_side = signed_line_distance(previous_point, self.line)
            current_side = signed_line_distance(current_point, self.line)

            crossed = (
                abs(previous_side) >= self.crossing_margin_px
                and abs(current_side) >= self.crossing_margin_px
                and previous_side * current_side < 0
            )
            if crossed:
                self.counted_ids.add(track.track_id)
                self.counts[track.class_name] += 1

        return dict(self.counts)

    @property
    def total(self) -> int:
        return sum(self.counts.values())
