from __future__ import annotations

import csv
import shutil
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


def source_path(row: dict[str, str]) -> Path | None:
    video_name = row["video_name"]
    scenario_folder = SCENARIO_FOLDERS.get(row.get("scenario", ""), "")
    candidates = [FINAL_VIDEO_DIR / video_name]
    if scenario_folder:
        candidates.append(FINAL_VIDEO_DIR / scenario_folder / video_name)
    return next((path for path in candidates if path.exists()), None)


def main() -> None:
    with METADATA_PATH.open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))

    RAW_VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    missing: list[str] = []
    staged = 0
    for row in rows:
        source = source_path(row)
        if source is None:
            missing.append(row["video_name"])
            continue
        target = RAW_VIDEO_DIR / row["video_name"]
        shutil.copy2(source, target)
        staged += 1
        print(f"staged {source.relative_to(PROJECT_ROOT)} -> {target.relative_to(PROJECT_ROOT)}")

    print("")
    print(f"Staged final defense videos: {staged}/{len(rows)}")
    if missing:
        print("Missing source videos:")
        for video_name in missing:
            print(f"- {video_name}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
