import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from traffic_ai.anomaly import AnomalyDetector
from traffic_ai.drawing import _event_track_ids
from traffic_ai.types import Track


def _track(
    track_id: int,
    bbox: tuple[float, float, float, float],
    positions: list[tuple[float, float]] | None = None,
) -> Track:
    track = Track(
        track_id=track_id,
        bbox=bbox,
        class_name="car",
        confidence=0.91,
        last_seen_frame=5,
        hits=4,
    )
    track.positions.extend(positions or [track.center, track.center, track.center])
    return track


class CollisionOverlapTests(unittest.TestCase):
    def _detector(self) -> AnomalyDetector:
        return AnomalyDetector(
            stopped_speed_px=1.5,
            stopped_min_frames=30,
            stopped_prior_motion_px=28.0,
            high_speed_min_px=10.0,
            high_speed_ratio=2.4,
            high_speed_min_frames=2,
            high_speed_window_frames=6,
            high_speed_window_min_px=65.0,
            risky_approach_min_distance_px=32.0,
            risky_approach_box_ratio=0.35,
            risky_approach_closing_px=70.0,
            risky_approach_window_frames=12,
            risky_approach_min_track_hits=12,
            collision_overlap_min_iou=0.06,
            collision_overlap_min_area_ratio=0.18,
            collision_overlap_min_track_hits=3,
            collision_overlap_min_motion_px=10.0,
            collision_overlap_motion_window_frames=6,
            wrong_way_direction="off",
            wrong_way_min_displacement=45.0,
        )

    def test_bbox_overlap_creates_collision_event(self) -> None:
        detector = self._detector()

        events = detector.update(
            [
                _track(
                    1,
                    (10.0, 10.0, 110.0, 70.0),
                    [(20.0, 40.0), (40.0, 40.0), (60.0, 40.0)],
                ),
                _track(2, (80.0, 20.0, 160.0, 80.0)),
            ],
            frame_index=5,
            fps=25.0,
        )

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].event_type, "Collision / bbox overlap")
        self.assertEqual(events[0].risk_level, "Critical")
        self.assertEqual(_event_track_ids(events[0]), {1, 2})

    def test_stationary_parked_overlap_is_ignored(self) -> None:
        detector = self._detector()

        events = detector.update(
            [
                _track(1, (10.0, 10.0, 110.0, 70.0)),
                _track(2, (80.0, 20.0, 160.0, 80.0)),
            ],
            frame_index=5,
            fps=25.0,
        )

        self.assertEqual(events, [])

    def test_duplicate_detection_overlap_is_ignored(self) -> None:
        detector = self._detector()

        events = detector.update(
            [
                _track(
                    8,
                    (100.0, 100.0, 220.0, 170.0),
                    [(120.0, 135.0), (145.0, 135.0), (160.0, 135.0)],
                ),
                _track(
                    9,
                    (101.0, 100.0, 221.0, 170.0),
                    [(120.5, 135.0), (145.5, 135.0), (160.5, 135.0)],
                ),
            ],
            frame_index=5,
            fps=25.0,
        )

        self.assertEqual(events, [])


if __name__ == "__main__":
    unittest.main()
