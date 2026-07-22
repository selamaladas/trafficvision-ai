# Architecture and Flow Diagrams

Project:

```text
TrafficVision AI: Web-Based Intelligent Traffic Behavior Analysis System
```

## 1. High-Level Architecture

```text
Traffic Video
     |
     v
YOLOv8 Detection
     |
     v
Object Tracking
     |
     v
Temporal Feature Extraction
     |
     v
Behavior Analysis
     |
     v
Normal / Anormal Classification
     |
     v
Evidence Generation
     |
     v
SQLite Database
     |
     v
Web Dashboard + Reports
```

## 2. Mermaid Architecture Diagram

Use this in Markdown-compatible tools:

```mermaid
flowchart TD
    A[Traffic Video Dataset] --> B[Frame Reading with OpenCV]
    B --> C[YOLOv8 Object Detection]
    C --> D[Object Tracking]
    D --> E[Temporal Feature Extraction]
    E --> F[Behavior Analysis]
    F --> G[Normal / Anormal Classification]
    G --> H[Evidence Image Generation]
    G --> I[Annotated Video Generation]
    H --> J[SQLite Database]
    I --> J
    G --> J
    J --> K[Web Dashboard]
    J --> L[Reports: HTML / PDF / CSV / JSON]
```

## 3. Layered System Architecture

```text
+---------------------------------------------------------+
| Web Dashboard Layer                                     |
| Login, Dashboard, Dataset, Analysis, Events, Reports    |
+---------------------------------------------------------+
| Database Layer                                          |
| users, videos, analysis_runs, behavior_events, reports  |
+---------------------------------------------------------+
| Reporting Layer                                         |
| HTML, PDF, CSV, JSON, analyzed video, evidence images   |
+---------------------------------------------------------+
| Classification Layer                                    |
| Normal / Anormal decision + reason + risk level         |
+---------------------------------------------------------+
| Behavior Analysis Layer                                 |
| wrong-way, sudden stop, risky approach, congestion      |
+---------------------------------------------------------+
| Temporal Feature Extraction Layer                       |
| track history, speed, stop duration, direction, distance|
+---------------------------------------------------------+
| Tracking Layer                                          |
| track IDs, object centers, motion history               |
+---------------------------------------------------------+
| Detection Layer                                         |
| YOLOv8 traffic object detection                         |
+---------------------------------------------------------+
| Dataset Layer                                           |
| traffic videos + metadata.csv                           |
+---------------------------------------------------------+
```

## 4. Data Flow Diagram

```mermaid
flowchart LR
    U[Admin User] -->|selects/uploads video| W[Web App]
    W -->|analysis request| P[TrafficVideoAnalyzer]
    P --> D[YOLO Detector]
    D --> T[Tracker]
    T --> A[Anomaly Detector]
    T --> C[Counter + Congestion]
    A --> R[Reports Generator]
    C --> R
    R --> F[(Report Files)]
    R --> DB[(SQLite Database)]
    DB --> W
    F --> W
    V[Viewer User] -->|read-only access| W
```

## 5. Video Behavior Analysis Flow

This diagram follows the idea of video classification: a video is not a single image; it is a temporal sequence of frames.

```text
Video
  |
  v
Frame Sequence
  |
  v
Object Detection per Frame
  |
  v
Track Same Object Across Frames
  |
  v
Extract Motion Features
  |
  +--> speed in pixels/frame
  +--> stop duration
  +--> movement direction
  +--> distance between tracked objects
  +--> active track count
  |
  v
Behavior Rules
  |
  +--> sudden stop
  +--> wrong-way movement
  +--> near collision / risky approach
  +--> relative high-speed movement
  +--> heavy congestion
  |
  v
Normal / Anormal Traffic Behavior
```

## 6. Database Relationship Diagram

```mermaid
erDiagram
    users ||--o{ analysis_runs : creates
    videos ||--o{ analysis_runs : analyzed_as
    analysis_runs ||--o{ detected_objects : contains
    analysis_runs ||--o{ behavior_events : contains
    analysis_runs ||--o{ evidence_images : stores
    behavior_events ||--o{ evidence_images : has
    analysis_runs ||--o{ reports : generates
    users ||--o{ login_events : produces

    users {
        int id
        string username
        string role
        string created_at
    }
    videos {
        int id
        string video_name
        string source_video
        string label
        string scenario
    }
    analysis_runs {
        int id
        string video_name
        string behavior_classification
        int total_count
        int event_count
    }
    behavior_events {
        int id
        string event_type
        int track_id
        float time_seconds
        string risk_level
    }
    reports {
        int id
        string report_type
        string report_path
    }
```

## 7. Deployment View

```text
Windows Local Machine
|
+-- Python Application
|   +-- traffic_ai.web_app Flask server
|   +-- traffic_ai.video_processor analysis pipeline
|
+-- Local Files
|   +-- dataset/
|   +-- outputs/
|   +-- reports/
|
+-- SQLite Database
|   +-- database/trafficvision.db
|
+-- Browser
    +-- http://127.0.0.1:8501/login
```

## 8. Defense Explanation

```text
Bu mimaride YOLOv8 sadece detection katmanidir. Projenin ana katkisi, detection sonucundaki nesneleri zaman boyunca takip ederek temporal feature extraction ve behavior analysis yapmasidir. Normal / Anormal karari tek bir frame'den degil, tracked object motion history uzerinden verilir.
```
