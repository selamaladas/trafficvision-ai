import argparse
import csv
import json
import re
import shutil
import zipfile
from pathlib import Path


VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".mpg", ".mpeg"}
DEFAULT_DATASET_SLUG = "aryashah2k/highway-traffic-videos-dataset"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Download or import a Kaggle traffic-video dataset into the local dataset/ folder."
    )
    parser.add_argument(
        "--dataset-slug",
        default=DEFAULT_DATASET_SLUG,
        help="Kaggle dataset slug, for example aryashah2k/highway-traffic-videos-dataset.",
    )
    parser.add_argument("--output", default="dataset", help="Local dataset folder.")
    parser.add_argument("--limit", type=int, default=8, help="Maximum number of videos to import.")
    parser.add_argument("--line-y", type=int, default=None, help="Default counting line Y for metadata. Omit for automatic placement.")
    parser.add_argument("--max-frames", type=int, default=300, help="Default max frames for demo analysis.")
    parser.add_argument(
        "--source-dir",
        default=None,
        help="Import videos from an already downloaded/unzipped directory instead of downloading.",
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Skip Kaggle download and only import from --source-dir.",
    )
    return parser


def safe_name(value: str) -> str:
    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())
    return name.strip("._") or "video"


def infer_label(path: Path) -> tuple[str, str]:
    text = str(path).lower()
    if "heavy" in text:
        return "highway", "heavy_congestion"
    if "medium" in text or "moderate" in text:
        return "highway", "moderate_congestion"
    if "light" in text:
        return "highway", "light_traffic"
    if "normal" in text:
        return "traffic", "normal"
    if "abnormal" in text or "anomaly" in text:
        return "traffic", "potential_anomaly"
    return "traffic", "unlabeled_traffic_video"


def download_kaggle_dataset(dataset_slug: str, download_dir: Path) -> Path:
    try:
        from kaggle.api.kaggle_api_extended import KaggleApi
    except ImportError as exc:
        raise RuntimeError(
            "Kaggle package is not installed. Run: pip install kaggle"
        ) from exc

    download_dir.mkdir(parents=True, exist_ok=True)
    api = KaggleApi()
    api.authenticate()
    api.dataset_download_files(dataset_slug, path=str(download_dir), unzip=False)

    zip_files = sorted(download_dir.glob("*.zip"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not zip_files:
        raise FileNotFoundError(f"Kaggle download finished but no zip file was found in {download_dir}")
    return zip_files[0]


def unzip_dataset(zip_path: Path, extract_dir: Path) -> Path:
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(extract_dir)
    return extract_dir


def find_videos(source_dir: Path) -> list[Path]:
    return sorted(
        path
        for path in source_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS
    )


def import_videos(
    source_dir: Path,
    output_dir: Path,
    dataset_slug: str,
    limit: int,
    line_y: int,
    max_frames: int,
) -> list[dict[str, str]]:
    raw_dir = output_dir / "raw_videos"
    annotations_dir = output_dir / "annotations"
    raw_dir.mkdir(parents=True, exist_ok=True)
    annotations_dir.mkdir(parents=True, exist_ok=True)

    videos = find_videos(source_dir)
    if not videos:
        raise FileNotFoundError(f"No video files found under {source_dir}")

    selected = videos[:limit] if limit > 0 else videos
    rows: list[dict[str, str]] = []
    used_names: set[str] = set()
    for index, video_path in enumerate(selected, start=1):
        scenario, label = infer_label(video_path)
        base_name = safe_name(video_path.name)
        target_name = base_name
        if target_name in used_names or (raw_dir / target_name).exists():
            target_name = f"{index:03d}_{base_name}"
        used_names.add(target_name)

        target_path = raw_dir / target_name
        shutil.copy2(video_path, target_path)
        rows.append(
            {
                "video_name": target_name,
                "scenario": scenario,
                "label": label,
                "description": f"Kaggle source {dataset_slug}; imported from {video_path.name}",
                "line_y": str(line_y) if line_y is not None else "",
                "max_frames": str(max_frames),
                "wrong_way_direction": "off",
                "source": "kaggle",
                "kaggle_dataset": dataset_slug,
            }
        )

    metadata_path = annotations_dir / "dataset_metadata.csv"
    with metadata_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "video_name",
                "scenario",
                "label",
                "description",
                "line_y",
                "max_frames",
                "wrong_way_direction",
                "source",
                "kaggle_dataset",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    source_info = {
        "source": "kaggle",
        "dataset_slug": dataset_slug,
        "imported_video_count": len(rows),
        "metadata": str(metadata_path),
    }
    (output_dir / "source_kaggle.json").write_text(
        json.dumps(source_info, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return rows


def main() -> None:
    args = build_parser().parse_args()
    output_dir = Path(args.output)
    cache_dir = output_dir / "kaggle_cache"

    if args.skip_download:
        if not args.source_dir:
            raise ValueError("--skip-download requires --source-dir")
        source_dir = Path(args.source_dir)
    elif args.source_dir:
        source_dir = Path(args.source_dir)
    else:
        zip_path = download_kaggle_dataset(args.dataset_slug, cache_dir)
        source_dir = unzip_dataset(zip_path, cache_dir / "extracted")

    rows = import_videos(
        source_dir=source_dir,
        output_dir=output_dir,
        dataset_slug=args.dataset_slug,
        limit=args.limit,
        line_y=args.line_y,
        max_frames=args.max_frames,
    )

    print("Kaggle dataset import completed")
    print(f"Dataset slug: {args.dataset_slug}")
    print(f"Imported videos: {len(rows)}")
    print(f"Raw videos: {output_dir / 'raw_videos'}")
    print(f"Metadata: {output_dir / 'annotations' / 'dataset_metadata.csv'}")


if __name__ == "__main__":
    main()
