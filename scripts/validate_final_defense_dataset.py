from __future__ import annotations

import csv
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
METADATA_PATH = PROJECT_ROOT / "dataset" / "annotations" / "final_defense_dota_cadp_14_metadata.csv"
RAW_VIDEO_DIR = PROJECT_ROOT / "dataset" / "raw_videos"
FINAL_VIDEO_DIR = PROJECT_ROOT / "dataset" / "final_defense_dataset" / "videos"


SCENARIO_FOLDERS = {
    "normal_traffic": "normal",
    "near_collision": "near_collision",
    "risky_approach": "near_collision",
    "accident": "accident",
    "sudden_stop": "sudden_stop",
    "high_relative_speed": "high_relative_speed",
}


def candidates(row: dict[str, str]) -> list[Path]:
    video_name = row["video_name"]
    scenario_folder = SCENARIO_FOLDERS.get(row.get("scenario", ""), "")
    paths = [RAW_VIDEO_DIR / video_name, FINAL_VIDEO_DIR / video_name]
    if scenario_folder:
        paths.append(FINAL_VIDEO_DIR / scenario_folder / video_name)
    return paths


def main() -> None:
    with METADATA_PATH.open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))

    ready = 0
    missing: list[str] = []
    for row in rows:
        found = next((path for path in candidates(row) if path.exists()), None)
        if found:
            ready += 1
            print(f"ready   {row['video_name']} -> {found.relative_to(PROJECT_ROOT)}")
        else:
            missing.append(row["video_name"])
            print(f"missing {row['video_name']} ({row['source_dataset']} / {row['event_type']})")

    print("")
    print(f"Final defense dataset readiness: {ready}/{len(rows)} videos")
    if missing:
        print("Missing videos:")
        for video_name in missing:
            print(f"- {video_name}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
