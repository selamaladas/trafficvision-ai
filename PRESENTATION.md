# TrafficVision AI: Video Tabanlı Normal / Anormal Trafik Davranışı Analiz Sistemi

## Project Idea

TrafficVision AI is a computer vision system for analyzing normal and anormal traffic behavior in recorded road videos.

The main point to defend:

YOLO is used as the first object detection stage. The actual project contribution is the analysis layer above YOLO: tracking objects over time, extracting motion features, comparing their motion against normal traffic behavior, classifying the video as Normal or Anormal, and generating evidence-based reports.

The system does not issue tickets, fines, or police decisions. It highlights potential abnormal behavior for human review.

## Final Defense Sentence

```text
Bu proje yalnızca YOLO ile nesne tespiti yapan bir demo değildir. Sistem, trafik videolarındaki araç hareketlerini zaman boyunca analiz ederek normal ve anormal trafik davranışlarını sınıflandırmayı amaçlayan web tabanlı bir yapay zeka prototipidir.
```

## Current Prototype Scope

This stage does not use the full dataset. A small subset is selected for a working prototype. The goal is to show that the system can process recorded videos, extract behavior features over time, and classify each video as Normal traffic behavior or Anormal traffic behavior.

Ready Turkish sentence:

```text
Bu aşamada veri setinin tamamı kullanılmamıştır. Prototip için veri setinden küçük bir alt küme seçilmiştir. Sistem bu videolardan hareket özellikleri çıkararak trafik davranışını normal veya anormal olarak sınıflandırmaktadır.
```

## Problem Statement

Many simple traffic video systems stop at object detection: they show that a car exists in the frame. This project goes further by asking:

- How many vehicles crossed the monitored road line?
- Is the road lightly loaded, moderately congested, or heavily congested?
- Did a tracked object move against the expected direction?
- Did a tracked object stop for an unusual period?

So the problem is:

Analyze recorded traffic videos and flag potential abnormal or risky behavior patterns.

## Selected Use Cases

Focus on these use cases during the defense:

- Traffic congestion analysis.
- Potential wrong-way behavior analysis when the road direction is configured for the selected video.
- Potential sudden-stop behavior analysis.
- Potential relative high-speed behavior analysis.
- Potential near-collision / risky approach analysis.

Avoid saying the system solves every traffic problem. The stronger academic answer is that the project selects clear, testable use cases and builds the pipeline around them.

## Processing Pipeline

```text
Dataset -> Video Analysis -> YOLOv8 Detection -> Tracking -> Temporal Feature Extraction -> Normal / Anormal Classification -> Web Dashboard -> Reports
```

1. Video input: OpenCV reads a recorded road video frame by frame.
2. Detection: YOLOv8 detects cars, buses, trucks, motorcycles, bicycles, and people.
3. Tracking IDs: a tracker assigns an ID to each object and follows its center point across frames.
4. Counting Line: a virtual line counts objects when their tracked centers cross it.
5. Congestion Analysis: active track count and pixel movement estimate traffic condition.
6. Behavior Analysis: tracked motion is checked for potential wrong-way movement, sudden stops, relative high-speed movement, and risky approach between tracked objects.
7. Normal/Anormal Classification: if an event or heavy congestion is detected, the video is marked Anormal; otherwise it is marked Normal.
8. Dashboard Report: the system exports an annotated video, dashboard, JSON, CSV, and event evidence frames.

## Architecture Diagram

```text
Dataset Layer
↓
Detection Layer (YOLOv8)
↓
Tracking Layer
↓
Feature Extraction Layer
↓
Behavior Analysis Layer
↓
Normal / Anormal Classification Layer
↓
Reporting Layer and Monitoring Console
```

## Normal / Anormal Logic

Normal traffic behavior:

- Vehicles move with the expected traffic flow.
- No sudden stop event is detected.
- No wrong-way movement is detected.
- No relative high-speed movement is detected.
- No risky approach / near-collision indicator is detected.
- Congestion is not heavy.

Anormal traffic behavior:

- Potential wrong-way movement is detected.
- Potential sudden stop is detected.
- Potential relative high-speed movement is detected.
- Potential near-collision / risky approach is detected.
- Heavy congestion or sudden congestion increase is detected.

Safe defense sentence:

```text
Bu araç kesin ihlal yaptı demiyoruz. Sistem sadece bu bölüm anormal trafik davranışı içeriyor diyerek insan incelemesi için işaretleme yapıyor.
```

Temporal dependency sentence:

```text
Bu projede yalnızca görüntü tabanlı nesne tespiti yapılmamaktadır. Araç hareketleri zaman boyunca takip edilerek ani durma, riskli yaklaşma ve normal/anormal trafik davranışı gibi zamansal özellikler analiz edilmektedir.
```

## Technologies

- Python
- OpenCV
- YOLOv8 through Ultralytics
- NumPy
- Flask web dashboard
- SQLite database
- PySide6 desktop interface
- Rule-based behavior analysis over tracked motion

## Main Features

- Video input from MP4, AVI, MOV, and MKV.
- Object detection for common traffic classes.
- Object tracking with unique IDs.
- Vehicle counting using a configurable virtual line.
- Congestion estimation: light traffic, moderate congestion, or heavy congestion.
- Potential wrong-way behavior analysis.
- Potential sudden-stop behavior analysis.
- Potential relative high-speed behavior analysis based on pixel motion compared with the scene reference.
- Potential risky approach analysis based on two tracked objects getting closer over consecutive frames.
- Output video with bounding boxes, IDs, count line, and live metrics.
- Evidence images for detected behavior events.
- JSON, CSV, and HTML dashboard reports.
- Professional web dashboard with login, dataset page, results page, events page, reports, and evidence gallery.
- Desktop GUI with demo video support.

## Demo Steps

1. Open `run_gui.bat`.
2. Click `Use Demo Video`.
3. Keep `Counting line Y` at `420`.
4. Keep `Max frames` at `300` for a fast demo.
5. Click `Start Analysis`.
6. After analysis finishes, click:
   - `Open Analyzed Video`
   - `Open Dashboard`
   - `Open Output Folder`

## Current Demo Result

The included demo run on `videos/traffic_sample.mp4` produced:

- Total count: 15 cars.
- Traffic state: Moderate congestion.
- Potential behavior events: 0 in the current demo clip.
- Note: the current demo clip is used for traffic counting, tracking, and congestion analysis. A separate calibrated behavior clip should be used to demonstrate a real wrong-way movement pattern.
- Analyzed video: `outputs/traffic_sample_analyzed.mp4`.
- Dashboard: `reports/traffic_sample_dashboard.html`.

## What to Explain

Do not present the project as "I used YOLO." Present it like this:

YOLO detects objects in each frame. Then the system tracks each object across time. After tracking, the project analyzes movement behavior: line crossing, congestion state, potential wrong-way movement, sudden stops, and relative high-speed movement. The dashboard shows the results and saves evidence frames so flagged events can be reviewed visually.

## Strong Academic Sentence

YOLO was used as an initial detection stage, then a behavior analysis layer was developed on top of the detection results to extract road-state indicators and potential abnormal traffic behavior events from recorded video.

## Simple Two-Minute Explanation

Hello, this project is TrafficVision AI, a system for analyzing traffic behavior in recorded road videos. The system reads a video frame by frame and uses YOLO only as the detection stage. After detection, it tracks each object with a unique ID, counts vehicles crossing a virtual line, estimates congestion, and flags potential behavior events such as wrong-way movement, sudden stops, and relative high-speed movement.

The output is not only bounding boxes. The system generates an annotated video, a visual dashboard, JSON and CSV reports, and evidence images for detected behavior events. This makes the result reviewable because each event has a time, object ID, description, and frame evidence.

In this demo, the system analyzed `traffic_sample.mp4`. It counted 15 cars and estimated the traffic state as moderate congestion. The demo clip does not provide a clear abnormal behavior event, so the dashboard does not claim one.

## Dashboard Walkthrough

1. Start from the KPI cards:
   - Total counted objects
   - Traffic condition
   - Behavior event types
   - Processing speed
2. Show `Behavior Analysis Modules` and point out the named outputs:
   - Moderate congestion
- Potential wrong-way behavior
- Potential sudden-stop behavior
- Potential relative high-speed behavior
3. Open the analyzed video and point out:
   - Bounding boxes
   - Track IDs
   - Counting line
   - Live count
   - Congestion text
4. Move to `Traffic Flow by Class` and explain class-based counting.
5. Move to `Behavior Event Log` and explain that events are named, not generic:
   - Wrong-way movement
   - Sudden stop
6. Move to `Event Evidence Gallery` and show the saved event frames.
7. Finish with `Processing Pipeline` and explain that the intelligence is in the tracking and behavior analysis after YOLO.

## Defense Answers

If asked "What does your system do?":

This system analyzes recorded traffic videos to report traffic behavior. It detects vehicles, tracks them over time, counts line crossings, estimates congestion, flags potential wrong-way movement, sudden stops, and relative high-speed movement, and generates a dashboard with evidence for each event.

If asked "Is this only YOLO?":

No. YOLO is only the first detection stage. The project adds tracking, counting, congestion analysis, event rules, evidence extraction, and dashboard reporting on top of YOLO.

If asked "What are normal and abnormal behaviors?":

Normal behavior means tracked objects move with the expected traffic flow without unusual stopping and with a motion pattern close to other vehicles in the scene. Potential abnormal behavior includes wrong-way movement, long stopping, aggressive relative movement, and congestion patterns that require attention.

## Dataset Direction

The project now uses a local dataset structure instead of only a single loose video file:

```text
dataset/
├── raw_videos/
│   ├── traffic_sample.mp4
│   └── smoke_test.mp4
├── annotations/
│   └── dataset_metadata.csv
└── README_DATASET.md
```

The dataset contains recorded traffic videos and metadata labels such as scenario, label, description, counting-line position, and frame limit. The system can read the metadata file and analyze each video one by one:

```bash
python main.py --dataset dataset\annotations\dataset_metadata.csv
```

For a larger committee demo, the dataset can be imported from Kaggle:

```bash
python scripts\download_kaggle_dataset.py --dataset-slug aryashah2k/highway-traffic-videos-dataset --limit 8
python main.py --dataset dataset\annotations\dataset_metadata.csv
```

The Kaggle dataset is used for testing and scenario comparison, not for training YOLO.

For stronger academic evaluation, the next dataset target is DoTA because it includes abnormal traffic event categories such as collisions, illegal turns, and other traffic anomalies.

## Model Discussion

Explain the comparison like this:

- YOLOv8 only: detects objects per frame.
- YOLOv8 + tracking: adds object identity and motion history.
- YOLOv8 + tracking + behavior rules: estimates congestion and flags potential wrong-way movement, sudden stops, or relative high-speed movement.
- CNN/LSTM future direction: can learn temporal abnormal behavior from labeled video datasets.

YOLOv8 was selected because it is fast, accurate enough for common traffic objects, and easy to integrate with OpenCV and tracking.

## Limitations

- Counting accuracy depends on camera angle, video quality, and counting line position.
- Wrong-way detection depends on a calibrated expected direction for the selected road or lane.
- Sudden stop and relative high-speed detection use pixel movement, not calibrated real-world speed.
- The current tracker is lightweight and can lose identity in heavy occlusion.
- Current behavior events are rule-based; a future model can learn abnormal behavior from labeled datasets.

## Future Work

- Evaluate on DoTA or another traffic anomaly dataset.
- Improve tracking with SORT or DeepSORT.
- Add lane-based analysis.
- Add real-world speed estimation using camera calibration.
- Add more behavior types such as illegal-turn indicators, collision-risk indicators, aggressive relative movement, and lane instability.
- Train or fine-tune a temporal model for abnormal traffic behavior.
