# TrafficVision AI

**Video-based traffic behavior analysis powered by YOLOv8, object tracking, and rule-based temporal reasoning.**

TrafficVision AI ingests recorded traffic footage and answers a question that goes beyond simple object detection: *does the traffic behavior in this clip look normal, or does it show signs of a risky event?* Detected vehicles are tracked across frames, their motion is analyzed over time, and the system produces an evidence-backed **Normal / Anormal** classification together with annotated video, JSON/CSV/PDF reports, and an interactive HTML dashboard.

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Detection](https://img.shields.io/badge/detection-YOLOv8-orange)
![Web](https://img.shields.io/badge/web-Flask-black)
![Desktop](https://img.shields.io/badge/desktop-PySide6-purple)

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Architecture Overview](#architecture-overview)
- [Folder Structure](#folder-structure)
- [Installation](#installation)
- [Usage](#usage)
- [Screenshots](#screenshots)
- [Testing](#testing)
- [Future Improvements](#future-improvements)
- [License](#license)
- [Author](#author)

---

## Overview

Most YOLO-based traffic demos stop at "a vehicle was detected in this frame." TrafficVision AI goes further by adding a **behavior analysis layer** on top of detection and tracking:

```text
Recorded Video → YOLOv8 Detection → Object Tracking → Temporal Feature Extraction
             → Normal / Anormal Classification → Reports & Dashboards
```

For every processed video, the system reports:

- A final **Normal traffic behavior** or **Anormal traffic behavior** verdict.
- The reasoning behind that verdict (e.g. potential wrong-way movement, sudden stop, relative high-speed movement, risky approach, or heavy congestion).
- Visual evidence frames for every flagged event.

The system is explicitly designed as a **decision-support tool**, not an enforcement system — it does not issue tickets or legal judgments; it flags patterns for human review.

## Features

- **YOLOv8 object detection** tuned for common traffic classes (car, bus, truck, motorcycle, bicycle, person).
- **Lightweight IoU-based multi-object tracker** that assigns stable IDs and motion history to every detected object.
- **Configurable virtual line counting** for directional vehicle counts.
- **Congestion estimation** (light / moderate / heavy) based on active tracks and average motion.
- **Temporal behavior-event detection**, including:
  - Potential wrong-way movement (direction-calibrated)
  - Potential sudden-stop behavior
  - Potential relative high-speed movement
  - Potential near-collision / risky approach
  - Potential collision / bounding-box overlap
- **Rule-based Normal/Anormal classification engine** with a single, consistent decision point shared by the CLI, web app, and database layer.
- **Multi-format reporting**: annotated output video, JSON, CSV, PDF, and a responsive HTML dashboard with evidence galleries.
- **Batch dataset processing** driven by CSV metadata, producing a comparative dataset-wide dashboard.
- **Desktop GUI** (PySide6) with login, demo video picker, configurable counting line, and quick-access buttons to outputs.
- **Web dashboard** (Flask) with authentication, Admin/Viewer roles, SQLite-backed analysis history, dataset overview, and an evidence gallery.
- **Dataset tooling scripts** for importing and preparing Kaggle, DoTA, and CADP source videos.

## Tech Stack

| Layer                | Technology                                             |
|----------------------|---------------------------------------------------------|
| Language             | Python 3.10+                                            |
| Object Detection     | Ultralytics YOLOv8                                       |
| Computer Vision      | OpenCV (`opencv-python`)                                 |
| Numerical Computing  | NumPy                                                    |
| Desktop UI           | PySide6 (Qt for Python)                                  |
| Web Framework        | Flask                                                    |
| Persistence          | SQLite (`database/trafficvision.db`)                     |
| Dataset Sourcing     | Kaggle API, DoTA, CADP                                   |
| Testing              | pytest                                                   |
| Packaging            | setuptools (`src/` layout, console-script entry points)  |

## Architecture Overview

```mermaid
flowchart LR
    A[Recorded Video] --> B[YOLOv8 Detector]
    B --> C[IoU Tracker]
    C --> D[Line Counter]
    C --> E[Congestion Analyzer]
    C --> F[Anomaly Detector]
    D --> G[Behavior Classifier]
    E --> G
    F --> G
    G --> H[Reporting Layer]
    G --> I[SQLite Database]
    H --> J[Web Dashboard]
    I --> J
    H --> K[Desktop GUI]
```

**Pipeline responsibilities:**

| Module | Responsibility |
|---|---|
| `detector.py` | Runs YOLOv8 inference and filters detections by class and confidence. |
| `tracker.py` | Assigns and maintains stable track IDs across frames using IoU matching. |
| `counter.py` | Counts objects crossing a configurable virtual line. |
| `congestion.py` | Estimates traffic density from active tracks and average speed. |
| `anomaly.py` | Detects temporal behavior events (wrong-way, sudden stop, high speed, risky approach, overlap). |
| `reports.py` | Applies the single source-of-truth Normal/Anormal classification rule and generates all report formats. |
| `drawing.py` | Renders annotated frames and evidence snapshots for flagged events. |
| `video_processor.py` | Orchestrates the full per-video pipeline (`TrafficVideoAnalyzer`). |
| `database.py` | Persists analysis runs, events, and dataset metadata to SQLite. |
| `cli.py` | Command-line interface for single-video and batch dataset analysis. |
| `gui.py` | PySide6 desktop application. |
| `web_app.py` | Flask web dashboard with authentication and role-based views. |

## Installation

```bash
git clone https://github.com/selamaladas/trafficvision-ai.git
cd trafficvision-ai

python -m venv .venv
.venv\Scripts\activate

pip install -r requirements.txt
pip install -e .
```

## Usage

### Analyze a single video (CLI)

```bash
python main.py --video path\to\traffic.mp4
```

### Batch-analyze a dataset

```bash
python main.py --dataset dataset\annotations\dataset_metadata.csv
```

### Run the desktop application

```bash
python main.py
```

### Run the web dashboard

```bash
python -m traffic_ai.web_app
```

Then open **http://127.0.0.1:8501**.

Default demo credentials (change before any real deployment):

| Role   | Username | Password   |
|--------|----------|------------|
| Admin  | `admin`  | `admin123` |
| Viewer | `viewer` | `viewer123`|

## Testing

```bash
pytest
```

## Future Improvements

- Replace the lightweight IoU tracker with **SORT/DeepSORT** for stronger identity stability in dense traffic.
- Calibrate real-world speed (km/h) instead of pixel-per-frame motion.
- Add a learned temporal model (CNN + LSTM/Transformer) trained on labeled DoTA/CADP clips.
- Scale the evaluation dataset to the full DoTA + CADP recommended split.
- Add multi-camera / multi-stream ingestion and live RTSP support.
- Harden the web dashboard with production-grade authentication.
- Add CI (lint + pytest) via GitHub Actions.

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

## Author

**Selam Aladas**
📧 [aladasselam530@gmail.com](mailto:aladasselam530@gmail.com)
🔗 [GitHub](https://github.com/selamaladas)

Contributions, issues, and feature requests are welcome — feel free to open an issue or submit a pull request.
