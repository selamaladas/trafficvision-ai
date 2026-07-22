from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ANNOTATIONS_PATH = PROJECT_ROOT / "dataset" / "annotations" / "annotations_CADP.json"
METADATA_PATH = PROJECT_ROOT / "dataset" / "annotations" / "final_defense_dota_cadp_14_metadata.csv"
FINAL_DIR = PROJECT_ROOT / "dataset" / "final_defense_dataset" / "videos"
RAW_VIDEO_DIR = PROJECT_ROOT / "dataset" / "raw_videos"
NORMAL_FALLBACKS = [
    RAW_VIDEO_DIR / "cctv052x2004080516x01639.avi",
    RAW_VIDEO_DIR / "cctv052x2004080516x01640.avi",
    RAW_VIDEO_DIR / "cctv052x2004080516x01643.avi",
]
KNOWN_USED = {"0IPAgFHyRVI", "1tBtgW63TVI", "5IrqZnvHUsY", "HxaMiLNkP0Y"}

SCENARIO_FOLDERS = {
    "normal_traffic": "normal",
    "near_collision": "near_collision",
    "risky_approach": "near_collision",
    "accident": "accident",
    "sudden_stop": "sudden_stop",
    "high_relative_speed": "high_relative_speed",
}


def youtube_id(filename: str) -> str:
    return Path(filename).stem


def annotation_ids(want_boxes: bool) -> list[str]:
    with ANNOTATIONS_PATH.open(encoding="utf-8") as file:
        annotations = json.load(file)
    names = [name for name, value in annotations.items() if bool(value) == want_boxes]
    return [youtube_id(name) for name in names]


def target_path(row: dict[str, str]) -> Path:
    folder = SCENARIO_FOLDERS.get(row["scenario"], "")
    return FINAL_DIR / folder / row["video_name"]


def download_video(yid: str, target: Path) -> bool:
    url = f"https://www.youtube.com/watch?v={yid}"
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
        url,
    ]
    print(f"trying CADP {yid} -> {target.name}")
    completed = subprocess.run(command, cwd=PROJECT_ROOT)
    return completed.returncode == 0 and target.exists() and target.stat().st_size > 100_000


def copy_normal_fallback(target: Path, index: int) -> bool:
    fallback = NORMAL_FALLBACKS[index % len(NORMAL_FALLBACKS)]
    if not fallback.exists():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(fallback, target)
    print(f"created {target.relative_to(PROJECT_ROOT)} from normal fallback {fallback.name}")
    return target.exists() and target.stat().st_size > 100_000


def main() -> None:
    with METADATA_PATH.open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))

    normal_ids = annotation_ids(want_boxes=False)
    anomaly_ids = annotation_ids(want_boxes=True)
    pools = {"Normal": normal_ids, "Anormal": anomaly_ids}
    used: set[str] = set(KNOWN_USED)
    normal_fallback_index = 0

    for row in rows:
        target = target_path(row)
        if target.exists() and target.stat().st_size > 100_000:
            print(f"already ready {target.relative_to(PROJECT_ROOT)}")
            continue

        pool = pools["Normal" if row["label"].lower() == "normal" else "Anormal"]
        if row["label"].lower() == "normal" and copy_normal_fallback(target, normal_fallback_index):
            normal_fallback_index += 1
            continue
        for yid in pool:
            if yid in used:
                continue
            used.add(yid)
            if download_video(yid, target):
                print(f"created {target.relative_to(PROJECT_ROOT)} from CADP {yid}")
                break
        else:
            raise SystemExit(f"could not download real CADP video for {row['video_name']}")

    print("")
    print("CADP final defense videos are ready.")


if __name__ == "__main__":
    main()
