from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
METADATA_PATH = PROJECT_ROOT / "dataset" / "annotations" / "dataset_metadata.csv"
RAW_VIDEO_DIR = PROJECT_ROOT / "dataset" / "raw_videos"
READY_ROOT = PROJECT_ROOT / "dataset" / "ready_traffic_dataset"
READY_ANNOTATIONS = READY_ROOT / "annotations"
READY_VIDEOS = READY_ROOT / "videos"


def label_folder(label: str) -> str:
    return "anormal" if label.strip().lower() in {"anormal", "abnormal"} else "normal"


def main() -> None:
    with METADATA_PATH.open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))

    READY_ANNOTATIONS.mkdir(parents=True, exist_ok=True)
    copied_rows: list[dict[str, str]] = []
    copied_count = 0

    for row in rows:
        video_name = row["video_name"]
        source = RAW_VIDEO_DIR / video_name
        if not source.exists():
            print(f"missing {video_name}")
            continue

        folder = READY_VIDEOS / label_folder(row.get("label", ""))
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / video_name
        shutil.copy2(source, target)
        copied_count += 1

        ready_row = dict(row)
        ready_row["ready_video_path"] = str(target.relative_to(READY_ROOT))
        copied_rows.append(ready_row)
        print(f"copied {video_name} -> {ready_row['ready_video_path']}")

    fieldnames = list(rows[0].keys()) + ["ready_video_path"] if rows else ["video_name", "ready_video_path"]
    ready_metadata = READY_ANNOTATIONS / "ready_dataset_metadata.csv"
    with ready_metadata.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(copied_rows)

    summary = {
        "dataset_name": "Ready CCTV + Demo Traffic Behavior Dataset",
        "total_videos": len(copied_rows),
        "normal_videos": sum(1 for row in copied_rows if label_folder(row.get("label", "")) == "normal"),
        "anormal_videos": sum(1 for row in copied_rows if label_folder(row.get("label", "")) == "anormal"),
        "metadata": str(ready_metadata.relative_to(PROJECT_ROOT)),
        "videos_root": str(READY_VIDEOS.relative_to(PROJECT_ROOT)),
    }
    with (READY_ROOT / "dataset_manifest.json").open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=2, ensure_ascii=False)

    print(f"ready dataset videos: {copied_count}")
    print(f"metadata: {ready_metadata.relative_to(PROJECT_ROOT)}")
    print(f"manifest: {(READY_ROOT / 'dataset_manifest.json').relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
