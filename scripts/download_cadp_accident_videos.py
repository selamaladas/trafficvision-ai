from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ANNOTATIONS_PATH = PROJECT_ROOT / "dataset" / "annotations" / "annotations_CADP.json"
OUTPUT_DIR = PROJECT_ROOT / "dataset" / "final_defense_dataset" / "videos" / "accident"
TARGET_NAMES = ["cadp_accident_01.mp4", "cadp_accident_02.mp4", "cadp_accident_03.mp4"]


def video_id(filename: str) -> str:
    return Path(filename).stem


def candidate_ids() -> list[str]:
    with ANNOTATIONS_PATH.open(encoding="utf-8") as file:
        annotations = json.load(file)
    with_boxes = [name for name, value in annotations.items() if value]
    without_boxes = [name for name, value in annotations.items() if not value]
    return [video_id(name) for name in [*with_boxes, *without_boxes]]


def download_one(youtube_id: str, target: Path) -> bool:
    url = f"https://www.youtube.com/watch?v={youtube_id}"
    command = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--no-playlist",
        "--merge-output-format",
        "mp4",
        "-f",
        "bv*[height<=720][ext=mp4]+ba[ext=m4a]/b[height<=720][ext=mp4]/best[height<=720]",
        "-o",
        str(target),
        url,
    ]
    print(f"trying {youtube_id} -> {target.name}")
    completed = subprocess.run(command, cwd=PROJECT_ROOT)
    if completed.returncode != 0:
        target.unlink(missing_ok=True)
        return False
    return target.exists() and target.stat().st_size > 100_000


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ids = candidate_ids()
    selected: list[tuple[str, str]] = []
    used: set[str] = set()

    for target_name in TARGET_NAMES:
        target = OUTPUT_DIR / target_name
        if target.exists() and target.stat().st_size > 100_000:
            print(f"already ready {target_name}")
            selected.append((target_name, "existing"))
            continue

        for youtube_id in ids:
            if youtube_id in used:
                continue
            used.add(youtube_id)
            if download_one(youtube_id, target):
                selected.append((target_name, youtube_id))
                break
        else:
            raise SystemExit(f"could not download a CADP video for {target_name}")

    print("")
    print("Downloaded CADP accident videos:")
    for target_name, youtube_id in selected:
        print(f"- {target_name}: {youtube_id}")


if __name__ == "__main__":
    main()
