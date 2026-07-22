from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
URLS_PATH = PROJECT_ROOT / "dataset" / "dota_official" / "DoTA_urls.txt"


def video_id(url: str) -> str:
    return url.rsplit("=", 1)[-1].strip()


def available(url: str) -> bool:
    command = [sys.executable, "-m", "yt_dlp", "--no-playlist", "--simulate", "--skip-download", url]
    completed = subprocess.run(command, cwd=PROJECT_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return completed.returncode == 0


def main() -> None:
    urls = [line.strip() for line in URLS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    found: list[str] = []
    for url in urls:
        yid = video_id(url)
        print(f"check {yid}")
        if available(url):
            found.append(yid)
            print(f"available {yid}")
        if len(found) >= 8:
            break
    print("")
    print("Available DoTA source videos:")
    for yid in found:
        print(yid)


if __name__ == "__main__":
    main()
