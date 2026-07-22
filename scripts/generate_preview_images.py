from __future__ import annotations

import argparse
from pathlib import Path

import cv2


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_VIDEO_DIR = PROJECT_ROOT / "dataset" / "raw_videos"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv"}


def preview_path(video_path: Path) -> Path:
    return OUTPUT_DIR / f"{video_path.stem}_preview.jpg"


def save_preview(video_path: Path, overwrite: bool) -> str:
    target = preview_path(video_path)
    if target.exists() and not overwrite:
        return f"skipped {video_path.name}"

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        return f"failed {video_path.name}: cannot open"

    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    frame_index = min(24, max(frame_count - 1, 0))
    if frame_index:
        capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)

    ok, frame = capture.read()
    capture.release()
    if not ok or frame is None:
        return f"failed {video_path.name}: cannot read frame"

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(target), frame)
    return f"generated {target.relative_to(PROJECT_ROOT)}"


def iter_videos(names: list[str]) -> list[Path]:
    if names:
        return [RAW_VIDEO_DIR / name for name in names]
    return sorted(
        path
        for path in RAW_VIDEO_DIR.iterdir()
        if path.is_file() and path.suffix.lower() in VIDEO_SUFFIXES and path.stem.lower() != "smoke_test"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate preview JPG images for raw traffic videos.")
    parser.add_argument("videos", nargs="*", help="Optional raw video filenames.")
    parser.add_argument("--overwrite", action="store_true", help="Regenerate existing preview images.")
    args = parser.parse_args()

    for video_path in iter_videos(args.videos):
        if not video_path.exists():
            print(f"missing {video_path.name}")
            continue
        print(save_preview(video_path, args.overwrite))


if __name__ == "__main__":
    main()
