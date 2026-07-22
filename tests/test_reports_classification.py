import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from traffic_ai.reports import classify_traffic_behavior
from traffic_ai.types import TrafficEvent


def _event(
    event_type: str,
    risk_score: int,
    confidence_score: float,
    risk_level: str = "Medium",
) -> TrafficEvent:
    return TrafficEvent(
        event_type=event_type,
        track_id=1,
        class_name="car",
        frame_index=10,
        time_seconds=0.4,
        description="test event",
        risk_level=risk_level,
        confidence_score=confidence_score,
        risk_score=risk_score,
    )


class ReportClassificationTests(unittest.TestCase):
    def test_low_confidence_candidate_does_not_flip_normal_video(self) -> None:
        classification, label, reason = classify_traffic_behavior(
            "Light traffic",
            [_event("Relative high-speed movement", risk_score=86, confidence_score=78.0)],
        )

        self.assertEqual(classification, "Normal trafik davranışı")
        self.assertEqual(label, "Normal")
        self.assertIn("anormal karar eşiğini geçmedi", reason)

    def test_heavy_congestion_alone_is_not_anomaly(self) -> None:
        classification, label, reason = classify_traffic_behavior("Heavy congestion", [])

        self.assertEqual(classification, "Normal trafik davranışı")
        self.assertEqual(label, "Normal")
        self.assertIn("Yoğun trafik var", reason)

    def test_strong_collision_flips_to_anomaly(self) -> None:
        classification, label, reason = classify_traffic_behavior(
            "Light traffic",
            [
                _event(
                    "Collision / bbox overlap",
                    risk_score=94,
                    confidence_score=91.0,
                    risk_level="Critical",
                )
            ],
        )

        self.assertEqual(classification, "Anormal trafik davranışı")
        self.assertEqual(label, "Anormal")
        self.assertIn("Potansiyel çarpışma", reason)

    def test_weak_collision_candidate_does_not_flip_to_anomaly(self) -> None:
        classification, label, reason = classify_traffic_behavior(
            "Light traffic",
            [
                _event(
                    "Collision / bbox overlap",
                    risk_score=84,
                    confidence_score=76.0,
                    risk_level="High",
                )
            ],
        )

        self.assertEqual(classification, "Normal trafik davranışı")
        self.assertEqual(label, "Normal")
        self.assertIn("anormal karar eşiğini geçmedi", reason)


if __name__ == "__main__":
    unittest.main()
