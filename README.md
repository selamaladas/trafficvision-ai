
# TrafficVision AI

**Video-based Normal / Abnormal Traffic Behavior Analysis System**

TrafficVision AI analyzes recorded road-traffic videos and classifies each clip as **Normal** or **Anormal (abnormal) traffic behavior**, backed by an explainable, rule-based reasoning trail. The system goes beyond single-frame object detection: it detects vehicles with **YOLOv8**, tracks them across frames, extracts temporal motion features, and evaluates those features against a configurable rule engine to flag potential wrong-way movement, sudden stops, relative high-speed movement, near-collisions, and congestion.

Results are exposed through three interfaces — a **command-line tool**, a **desktop application** (PySide6), and a **web dashboard** (Flask + SQLite) — and every analysis produces an annotated video, evidence frames, and JSON/CSV/PDF/HTML reports.

> The system does not issue tickets, fines, or legal decisions. It flags potential behavior events for human review.

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![YOLOv8](https://img.shields.io/badge/detection-YOLOv8-orange)
![Flask](https://img.shields.io/badge/web-Flask-black)
![PySide6](https://img.shields.io/badge/desktop-PySide6-6a5acd)
![OpenCV](https://img.shields.io/badge/vision-OpenCV-5c3ee8)
![License](https://img.shields.io/badge/license-MIT-green)

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Architecture Overview](#architecture-overview)
- [Folder Structure](#folder-structure)
- [Installation](#installation)
- [Usage](#usage)
- [Outputs](#outputs)
- [Testing](#testing)
- [Screenshots](#screenshots)
- [Future Improvements](#future-improvements)
- [License](#license)
- [Author](#author)

---

## Overview

Traditional object-detection demos answer a narrow question: *"Is there a vehicle in this frame?"* TrafficVision AI instead asks: *"How does this vehicle move over time, and does that motion differ from normal traffic flow?"*

The processing pipeline layers several independent stages on top of YOLOv8 detections — tracking, counting, congestion estimation, and temporal anomaly rules — before producing a final classification with a human-readable reason. This makes the output auditable: every "Anormal" verdict points back to a specific event, track ID, timestamp, and evidence frame.

The project also ships with dataset tooling to batch-process CSV-defined video scenarios (local clips, Kaggle highway footage, DoTA, and CADP sources) and generate a consolidated comparison dashboard.

## Features

- **YOLOv8 object detection** for common traffic classes: car, bus, truck, motorcycle, bicycle, and person.
- **Lightweight IoU-based multi-object tracking** that assigns a stable ID to each vehicle across frames.
- **Configurable virtual line counting** to count vehicles crossing a defined position in the frame.
- **Congestion estimation** (Light / Moderate / Heavy) derived from active track density and motion.
- **Temporal behavior-event detection**, including:
  - Potential wrong-way movement (direction-calibrated)
  - Potential sudden stop
  - Potential relative high-speed movement
  - Potential near-collision / risky approach
  - Potential collision / bounding-box overlap
- **Rule-based Normal / Anormal classification** with a single shared decision function (`classify_traffic_behavior`) used consistently across the CLI, reports, and database layers.
- **Multi-format reporting**: annotated output video, evidence frames, JSON, CSV, PDF, and an interactive HTML dashboard.
- **Desktop application** (PySide6) with login, a demo video picker, adjustable counting-line position, and an optional frame limit for fast demos.
- **Web dashboard** (Flask) with authenticated Admin/Viewer roles, SQLite-backed analysis history, dataset overview, an evidence gallery, and a monitoring console.
- **Batch dataset pipeline** driven by CSV metadata, producing a per-video report plus a consolidated dataset dashboard for side-by-side comparison.
- **Dataset acquisition scripts** for importing and preparing Kaggle, DoTA, and CADP video sources.

## Tech Stack

Detected automatically from the project's `pyproject.toml`, `requirements.txt`, and source tree:

| Layer | Technology |
|---|---|
| Language | Python 3.10+ |
| Object detection | [Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics) |
| Computer vision / video I/O | OpenCV (`opencv-python`) |
| Numerical processing | NumPy |
| Desktop GUI | PySide6 (Qt for Python) |
| Web application | Flask |
| Persistence | SQLite (`database/trafficvision.db`) |
| Dataset acquisition | Kaggle API |
| Testing | pytest / `unittest` |
| Packaging | setuptools (`src/` layout, `pyproject.toml`) |

## Architecture Overview

```mermaid
flowchart LR
    A[Recorded Video] --> B[OpenCV Frame Reader]
    B --> C[YOLOv8 Detector]
    C --> D[IoU Tracker]
    D --> E[Line Counter]
    D --> F[Congestion Analyzer]
    D --> G[Anomaly Detector]
    E --> H[Behavior Classifier]
    F --> H
    G --> H
    H --> I[Report Writers]
    I --> J[JSON / CSV / PDF]
    I --> K[HTML Dashboard]
    H --> L[SQLite Database]
    L --> M[Web Dashboard - Flask]
    H --> N[Desktop App - PySide6]
```

**Pipeline stages:**

1. **Frame reader** (`video_processor.py`) — reads the recorded video with OpenCV, frame by frame.
2. **Detector** (`detector.py`) — runs YOLOv8 inference and filters detections by class, confidence, and bounding-box area.
3. **Tracker** (`tracker.py`) — assigns and maintains stable track IDs across frames using IoU-based matching.
4. **Counter** (`counter.py`) — counts tracked objects crossing a configurable virtual line.
5. **Congestion analyzer** (`congestion.py`) — estimates traffic density from active tracks and average speed.
6. **Anomaly detector** (`anomaly.py`) — evaluates track motion history against temporal rules (wrong-way, sudden stop, high speed, near-collision, overlap).
7. **Behavior classifier** (`reports.py: classify_traffic_behavior`) — the single decision point that turns congestion + events into a Normal/Anormal verdict with a reason.
8. **Report writers** (`reports.py`, `drawing.py`) — generate the annotated video, evidence frames, and JSON/CSV/PDF/HTML reports.
9. **Presentation layer** — the Flask web app (`web_app.py`) and PySide6 desktop app (`gui.py`) surface results, backed by `database.py` for persisted analysis history.

All tunable thresholds (confidence, tracker distance, stop/speed/collision rules, etc.) are centralized in `config.py` as a single `AnalyzerConfig` dataclass.

## Folder Structure

```text
trafik/
├── src/traffic_ai/            # Core Python package
│   ├── detector.py            # YOLOv8 detection wrapper
│   ├── tracker.py             # IoU-based multi-object tracker
│   ├── counter.py             # Virtual-line vehicle counting
│   ├── congestion.py          # Congestion level estimation
│   ├── anomaly.py             # Temporal behavior-event rules
│   ├── geometry.py            # IoU / distance / line-crossing helpers
│   ├── drawing.py             # Frame annotation & evidence rendering
│   ├── reports.py             # Classification logic + JSON/CSV/PDF/HTML writers
│   ├── database.py            # SQLite persistence for the web app
│   ├── video_processor.py     # Pipeline orchestrator (TrafficVideoAnalyzer)
│   ├── config.py              # AnalyzerConfig (all tunable thresholds)
│   ├── types.py                # Shared dataclasses (Detection, Track, TrafficEvent, ...)
│   ├── cli.py                  # Command-line entry point
│   ├── gui.py                  # PySide6 desktop application
│   └── web_app.py              # Flask web application
├── scripts/                    # Dataset acquisition & maintenance utilities
├── dataset/                    # Raw videos, annotations, and dataset manifests
│   ├── raw_videos/
│   ├── annotations/
│   ├── dota_official/
│   ├── final_defense_dataset/
│   └── ready_traffic_dataset/
├── tests/                      # pytest / unittest test suite
├── reports/                    # Generated JSON/CSV/PDF/HTML reports (git-ignored)
├── outputs/                    # Annotated videos & evidence frames (git-ignored)
├── database/                   # SQLite database file
├── main.py                     # Unified entry point (GUI by default, CLI with args)
├── pyproject.toml              # Package metadata & console entry points
├── requirements.txt
└── README.md
```

## Installation

**Prerequisites:** Python 3.10+ and (optionally) a Kaggle API token for dataset import.

```bash
# 1. Clone the repository
git clone <repository-url>
cd trafik

# 2. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt
pip install -e .
```

The YOLOv8 nano weights (`yolov8n.pt`) are included in the repository root; Ultralytics will download them automatically on first run if missing.

## Usage

### Analyze a single video (CLI)

```bash
python main.py --video path\to\traffic.mp4
```

With a custom counting-line position:

```bash
python main.py --video videos\sample.mp4 --line-y 420
```

Fast demo run limited to the first 300 frames:

```bash
python main.py --video videos\traffic_sample.mp4 --line-y 420 --max-frames 300
```

### Batch-analyze a dataset (CLI)

```bash
python main.py --dataset dataset\annotations\dataset_metadata.csv
```

This reads each metadata row, analyzes the corresponding video in `dataset/raw_videos/`, writes a per-video report, and generates `reports/dataset_summary.csv` plus `reports/dataset_dashboard.html`.

### Import a Kaggle dataset

```bash
python scripts\download_kaggle_dataset.py --dataset-slug aryashah2k/highway-traffic-videos-dataset --limit 8
```

### Desktop interface

```bash
python main.py
# or
python -m traffic_ai.gui
```

On Windows, `start_project.bat` / `run_gui.bat` launch the same interface.

### Web dashboard

```bash
python -m traffic_ai.web_app
# or
start_web.bat
```

Then open [http://127.0.0.1:8501](http://127.0.0.1:8501).

Default demo credentials (change before any non-local deployment):

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Viewer | `viewer` | `viewer123` |

The web portal includes login, role-based access, SQLite-backed analysis history, a dataset overview, the Normal/Anormal behavior dashboard, an evidence gallery, and direct links to generated video/JSON/CSV/PDF/HTML outputs.

## Outputs

Every analysis produces:

- An annotated video in `outputs/`
- Evidence frames for detected events in `outputs/<video>_events/`
- A JSON report, a CSV report, and a PDF report in `reports/`
- An interactive HTML dashboard in `reports/`

## Testing

The `tests/` directory contains a pytest/`unittest` suite covering classification logic, collision/overlap anomaly rules, and event-visibility timing:

```bash
pytest
```

## Screenshots

> Add screenshots or GIFs to a `docs/screenshots/` folder and update the paths below.

| Desktop Application | Web Dashboard |
|---|---|
| ![Desktop app screenshot placeholder](docs/screenshots/desktop-app.png) | ![Web dashboard screenshot placeholder](docs/screenshots/web-dashboard.png) |

| Analysis Report | Evidence Gallery |
|---|---|
| ![HTML report screenshot placeholder](docs/screenshots/html-report.png) | ![Evidence gallery screenshot placeholder](docs/screenshots/evidence-gallery.png) |

## Future Improvements

- Replace the lightweight IoU tracker with **SORT / DeepSORT** for more stable identities in crowded scenes.
- Calibrate **real-world speed (km/h)** instead of relying on pixel-per-frame motion.
- Auto-calibrate expected lane direction instead of requiring a manual `wrong-way-direction` flag.
- Explore a **CNN/LSTM temporal model** trained on a labeled abnormal-traffic dataset (DoTA + CADP) as a learned alternative to the current rule-based classifier.
- Scale the dataset pipeline beyond the current demo subset toward the full DoTA/CADP evaluation split.
- Add multi-camera / multi-stream support and live (non-recorded) video ingestion.
- Containerize the web application (Docker) for simplified deployment.

## License

This project is licensed under the [MIT License](LICENSE).

## Author

**Maintained by [Your Name]**

- GitHub: [@your-username](https://github.com/your-username)
- Email: eminabdullah72@gmail.com

Contributions, issues, and feature requests are welcome — feel free to check the [issues page](../../issues) if you want to contribute.
