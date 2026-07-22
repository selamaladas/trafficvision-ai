import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from traffic_ai.database import TrafficDatabase
from traffic_ai.types import TrafficEvent


class DatabaseClassificationTests(unittest.TestCase):
    def test_record_uses_shared_normal_classification_for_weak_candidates(self) -> None:
        weak_event = TrafficEvent(
            event_type="Relative high-speed movement",
            track_id=1,
            class_name="car",
            frame_index=10,
            time_seconds=0.4,
            description="weak candidate",
            risk_level="Medium",
            confidence_score=78.0,
            risk_score=86,
        )
        result = SimpleNamespace(
            video_name="normal_highway_01.mp4",
            duration_seconds=12.0,
            total_count=5,
            congestion_level="Light traffic",
            events=[weak_event],
            counts={"car": 5},
            output_video="outputs/normal_highway_01_analyzed.mp4",
            html_report="reports/normal_highway_01_dashboard.html",
            json_report="reports/normal_highway_01_report.json",
            csv_report="reports/normal_highway_01_report.csv",
            pdf_report="reports/normal_highway_01_report.pdf",
            preview_image="outputs/normal_highway_01_preview.jpg",
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            database = TrafficDatabase(Path(temp_dir) / "trafficvision.db")
            run_id = database.record_analysis_result(None, result, "normal_highway_01.mp4")
            run = database.analysis_run(run_id)

        self.assertIsNotNone(run)
        self.assertEqual(run["behavior_classification"], "Normal")
        self.assertIn("anormal karar eşiğini geçmedi", run["diagnosis"])


if __name__ == "__main__":
    unittest.main()
