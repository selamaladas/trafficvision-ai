import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from traffic_ai.types import TrafficEvent
from traffic_ai.video_processor import TrafficVideoAnalyzer


class VideoProcessorEventDisplayTests(unittest.TestCase):
    def test_visible_events_expire_after_display_window(self) -> None:
        event = TrafficEvent(
            event_type="Collision / bbox overlap",
            track_id=1,
            class_name="car",
            frame_index=10,
            time_seconds=0.4,
            description="car ID 1 ve car ID 2 aynı karede üst üste bindi",
        )

        self.assertEqual(
            TrafficVideoAnalyzer._visible_events([event], frame_index=20, display_frames=50),
            [event],
        )
        self.assertEqual(
            TrafficVideoAnalyzer._visible_events([event], frame_index=80, display_frames=50),
            [],
        )


if __name__ == "__main__":
    unittest.main()
