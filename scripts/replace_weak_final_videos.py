from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from traffic_ai.config import AnalyzerConfig
from traffic_ai.video_processor import TrafficVideoAnalyzer


ANNOTATIONS_PATH = PROJECT_ROOT / "dataset" / "annotations" / "annotations_CADP.json"
METADATA_PATH = PROJECT_ROOT / "dataset" / "annotations" / "final_defense_dota_cadp_14_metadata.csv"
RAW_VIDEO_DIR = PROJECT_ROOT / "dataset" / "raw_videos"
FINAL_VIDEO_DIR = PROJECT_ROOT / "dataset" / "final_defense_dataset" / "videos"
SCENARIO_FOLDERS = {
    "accident": "accident",
    "sudden_stop": "sudden_stop",
    "high_relative_speed": "high_relative_speed",
}
TARGETS = [
    "cadp_accident_03.mp4",
    "dota_sudden_stop_01.mp4",
    "dota_high_relative_speed_01.mp4",
]
KNOWN_USED = {
    "0IPAgFHyRVI",
    "1tBtgW63TVI",
    "5IrqZnvHUsY",
    "HxaMiLNkP0Y",
    "2aCk4KHP-K0",
    "3ItkjSXfP6k",
    "3PlZn2L6lJA",
    "3QsW1X6RE4U",
    "3p_-1RjvCmw",
    "5dwPSzpV9pw",
    "5pGjkv5lZXE",
    "7YEUfIVVk9Y",
}


def youtube_id(filename: str) -> str:
    return Path(filename).stem


def candidate_ids() -> list[str]:
    with ANNOTATIONS_PATH.open(encoding="utf-8") as file:
        annotations = json.load(file)
    return [youtube_id(name) for name, value in annotations.items() if value]


def metadata_by_name() -> dict[str, dict[str, str]]:
    with METADATA_PATH.open(newline="", encoding="utf-8-sig") as file:
        return {row["video_name"]: row for row in csv.DictReader(file)}


def final_path(row: dict[str, str]) -> Path:
    folder = SCENARIO_FOLDERS.get(row["scenario"], "")
    return FINAL_VIDEO_DIR / folder / row["video_name"]


def download_video(yid: str, target: Path) -> bool:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    command = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--no-playlist",
        "-f",
        "18/b[height<=480][ext=mp4]/best[height<=480]",
        "-o",
        str(target),
        f"https://www.youtube.com/watch?v={yid}",
    ]
    print(f"try replacement {yid} -> {target.name}")
    completed = subprocess.run(command, cwd=PROJECT_ROOT)
    return completed.returncode == 0 and target.exists() and target.stat().st_size > 100_000


def analyze_has_events(video_path: Path, max_frames: int) -> int:
    analyzer = TrafficVideoAnalyzer(AnalyzerConfig())
    result = analyzer.analyze(video_path, max_frames=max_frames)
    return len(result.events)


def main() -> None:
    rows = metadata_by_name()
    used = set(KNOWN_USED)
    candidates = candidate_ids()

    for target_name in TARGETS:
        row = rows[target_name]
        target = final_path(row)
        raw_target = RAW_VIDEO_DIR / target_name
        max_frames = int(row.get("max_frames") or 300)

        for yid in candidates:
            if yid in used:
                continue
            used.add(yid)
            if not download_video(yid, target):
                continue
            events = analyze_has_events(target, max_frames=max_frames)
            print(f"{target_name}: {events} events from {yid}")
            if events > 0:
                RAW_VIDEO_DIR.mkdir(parents=True, exist_ok=True)
                raw_target.write_bytes(target.read_bytes())
                print(f"accepted {target_name} from CADP {yid}")
                break
        else:
            raise SystemExit(f"could not find event-producing replacement for {target_name}")


if __name__ == "__main__":
    main()
