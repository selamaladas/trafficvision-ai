# TrafficVision AI Dataset

This folder contains the small recorded-video subset used to test the TrafficVision AI behavior analysis pipeline.

The full dataset is not required for the current prototype. A small subset is enough to demonstrate the complete flow: dataset subset, YOLO detection, tracking, temporal feature extraction, Normal/Anormal classification, and dashboard reporting.

## Structure

```text
dataset/
├── raw_videos/
│   ├── traffic_sample.mp4
│   └── smoke_test.mp4
├── annotations/
│   └── dataset_metadata.csv
└── README_DATASET.md
```

## Metadata Columns

- `video_name`: video file name inside `dataset/raw_videos/`.
- `scenario`: traffic scene type or test scenario.
- `label`: subset label used by the prototype, either `Normal` or `Anormal`.
- `description`: short explanation of the video purpose.
- `line_y`: counting-line Y coordinate used during analysis.
- `max_frames`: optional frame limit for faster demo runs.
- `wrong_way_direction`: expected direction setting; `off` is used for uncalibrated clips.

## Academic Positioning

YOLO is used as a ready pre-trained detection model. This dataset is used for testing, comparing traffic scenarios, and generating analysis outputs. It is not currently used to train YOLO.

The system does not issue tickets, fines, or police decisions. It flags potential traffic behavior events for human review, such as relative high-speed movement compared with other tracked vehicles in the scene.

## Final Dataset Plan

The current files in `dataset/raw_videos/` are a working prototype subset. For the final academic evaluation, the recommended dataset direction is:

```text
Main Dataset: DoTA - Detection of Traffic Anomaly
Supporting Dataset: CADP - CCTV Traffic Camera Accident Dataset
Current Prototype Dataset: local/Kaggle highway subset
```

DoTA is the main choice because the project focuses on video-based normal/anormal traffic behavior analysis, not only object detection. It is suitable for traffic anomaly, abnormal driving events, action recognition, online action detection, and video-based anomaly detection tasks.

CADP is a supporting choice for visually clear accident and collision examples from traffic-camera style videos.

BDD100K is not selected as the starting point because it is a very large autonomous-driving multitask dataset rather than a focused abnormal-traffic-event dataset. DAD-style driver anomaly datasets are also not selected for the current scope because the project analyzes traffic behavior in videos, not driver-state behavior.

Recommended final subset size:

```text
DoTA: 5 normal videos
DoTA: 5 abnormal videos
CADP: 5 accident / collision videos
Total: 15 clear videos
```

This subset is enough for a graduation-project demo because each video can be explained with a behavior label, time range, event type, evidence frame, and dashboard report.

The compatible planning file for this final subset is:

```text
dataset/annotations/final_dota_cadp_15_subset_plan.csv
```

## Normal / Anormal Classification

For each video, the system extracts motion and traffic features:

- Vehicle count
- Congestion level
- Active tracks over time
- Average pixel movement
- Potential wrong-way movement
- Potential sudden stop
- Potential relative high-speed movement
- Potential risky approach / near collision

The final prototype output is:

```text
Normal traffic behavior
```

or:

```text
Anormal traffic behavior
```

The result includes the reason, for example:

- Anormal because potential wrong-way movement was detected.
- Anormal because sudden-stop behavior was detected.
- Anormal because heavy congestion increase was detected.
- Anormal because risky approach between tracked vehicles was detected.
- Normal because no abnormal motion event was detected.

## Run Dataset Analysis

```bash
python main.py --dataset dataset\annotations\dataset_metadata.csv
```

Fast demo command:

```bash
python main.py --dataset dataset\annotations\dataset_metadata.csv --max-frames 120
```

After running, each video receives its own report in `reports/`, and dataset-level outputs are written to:

```text
reports/dataset_summary.csv
reports/dataset_dashboard.html
```

## Current Prototype Import From Kaggle

The current prototype can still use this Kaggle highway subset to prove that the pipeline runs end to end:

```text
aryashah2k/highway-traffic-videos-dataset
```

Import command:

```bash
python scripts\download_kaggle_dataset.py --dataset-slug aryashah2k/highway-traffic-videos-dataset --limit 8
```

Then analyze the imported dataset:

```bash
python main.py --dataset dataset\annotations\dataset_metadata.csv
```
