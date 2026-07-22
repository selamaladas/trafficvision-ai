from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import cv2


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DOTA_DIR = PROJECT_ROOT / "dataset" / "dota_official"
TEMP_DIR = PROJECT_ROOT / "dataset" / "dota_official" / "download_cache"
FINAL_DIR = PROJECT_ROOT / "dataset" / "final_defense_dataset" / "videos"

TARGETS = [
    ("normal/normal_highway_01.mp4", "normal", ["moving_ahead_or_waiting", "turning"]),
    ("normal/normal_highway_02.mp4", "normal", ["moving_ahead_or_waiting", "turning"]),
    ("normal/normal_highway_03.mp4", "normal", ["moving_ahead_or_waiting", "turning"]),
    ("near_collision/dota_near_collision_01.mp4", "event", ["oncoming", "lateral"]),
    ("near_collision/dota_near_collision_02.mp4", "event", ["oncoming", "lateral"]),
    ("near_collision/dota_risky_approach_01.mp4", "event", ["lateral", "turning"]),
    ("near_collision/dota_risky_approach_02.mp4", "event", ["lateral", "turning"]),
    ("sudden_stop/dota_sudden_stop_01.mp4", "event", ["start_stop_or_stationary"]),
    ("sudden_stop/dota_sudden_stop_02.mp4", "event", ["start_stop_or_stationary"]),
    ("high_relative_speed/dota_high_relative_speed_01.mp4", "event", ["oncoming", "lateral"]),
    ("high_relative_speed/dota_high_relative_speed_02.mp4", "event", ["oncoming", "lateral"]),
]


def load_metadata() -> dict[str, dict]:
    data: dict[str, dict] = {}
    for name in ["metadata_val.json", "metadata_train.json"]:
        path = DOTA_DIR / name
        with path.open(encoding="utf-8") as file:
            data.update(json.load(file))
    return data


def youtube_id(clip_id: str) -> str:
    return clip_id.rsplit("_", 1)[0]


def matches(row: dict, needles: list[str]) -> bool:
    klass = str(row.get("anomaly_class", "")).lower()
    return any(needle in klass for needle in needles)


def download_youtube(yid: str) -> Path | None:
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    target = TEMP_DIR / f"{yid}.mp4"
    if target.exists() and target.stat().st_size > 100_000:
        return target

    command = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--no-playlist",
        "-f",
        "b[height<=480][ext=mp4]/18/best[height<=480]",
        "-o",
        str(target),
        f"https://www.youtube.com/watch?v={yid}",
    ]
    print(f"download DoTA source {yid}")
    completed = subprocess.run(command, cwd=PROJECT_ROOT)
    if completed.returncode != 0 or not target.exists() or target.stat().st_size <= 100_000:
        target.unlink(missing_ok=True)
        return None
    return target


def trim_clip(source: Path, target: Path, row: dict, mode: str) -> bool:
    capture = cv2.VideoCapture(str(source))
    if not capture.isOpened():
        return False

    fps = float(capture.get(cv2.CAP_PROP_FPS) or 30.0)
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 640)
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 360)
    total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

    video_start = int(row.get("video_start") or 0)
    anomaly_start = int(row.get("anomaly_start") or 0)
    anomaly_end = int(row.get("anomaly_end") or row.get("num_frames") or 120)
    # DoTA clip indices are stored as frame-like offsets. Ten fps is the public
    # clip rate, so this maps the official temporal window to YouTube time.
    base_second = video_start / 10.0
    if mode == "normal":
        start_second = base_second
        duration_second = max(5.0, min(10.0, max(anomaly_start / 10.0, 5.0)))
    else:
        start_second = base_second + max(anomaly_start / 10.0 - 2.0, 0.0)
        duration_second = max(6.0, min(12.0, (anomaly_end - anomaly_start) / 10.0 + 4.0))

    start_frame = int(start_second * fps)
    end_frame = min(int((start_second + duration_second) * fps), total_frames)
    if total_frames and start_frame >= total_frames:
        start_frame = 0
        end_frame = min(int(duration_second * fps), total_frames)
    if end_frame <= start_frame:
        end_frame = start_frame + int(duration_second * fps)

    target.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(target), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
    capture.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

    written = 0
    for _ in range(max(end_frame - start_frame, 1)):
        ok, frame = capture.read()
        if not ok or frame is None:
            break
        writer.write(frame)
        written += 1

    writer.release()
    capture.release()
    if written < max(20, int(fps * 2)):
        target.unlink(missing_ok=True)
        return False
    return target.exists() and target.stat().st_size > 100_000


def main() -> None:
    metadata = load_metadata()
    used_clips: set[str] = set()

    for relative_target, mode, class_needles in TARGETS:
        target = FINAL_DIR / relative_target
        if target.exists() and target.stat().st_size > 100_000:
            print(f"already ready {relative_target}")
            continue

        for clip_id, row in metadata.items():
            if clip_id in used_clips or not matches(row, class_needles):
                continue
            yid = youtube_id(clip_id)
            source = download_youtube(yid)
            if source is None:
                continue
            if trim_clip(source, target, row, mode):
                used_clips.add(clip_id)
                print(f"created {relative_target} from DoTA {clip_id} ({row.get('anomaly_class')})")
                break
        else:
            raise SystemExit(f"could not create {relative_target}")

    print("")
    print("DoTA final defense videos are ready.")


if __name__ == "__main__":
    main()
