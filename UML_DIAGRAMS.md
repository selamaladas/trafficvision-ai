# UML Diagrams

Project:

```text
TrafficVision AI: Web-Based Intelligent Traffic Behavior Analysis System
```

## 1. Use Case Diagram

```mermaid
flowchart LR
    Admin((Admin))
    Viewer((Viewer))

    UC1[Login]
    UC2[View Dashboard]
    UC3[View Dataset]
    UC4[Run Video Analysis]
    UC5[Upload / Select Video]
    UC6[View Analysis Details]
    UC7[View Events]
    UC8[Open Evidence Images]
    UC9[Download Reports]
    UC10[View Analysis History]
    UC11[View Reports Page]

    Admin --> UC1
    Admin --> UC2
    Admin --> UC3
    Admin --> UC4
    Admin --> UC5
    Admin --> UC6
    Admin --> UC7
    Admin --> UC8
    Admin --> UC9
    Admin --> UC10
    Admin --> UC11

    Viewer --> UC1
    Viewer --> UC2
    Viewer --> UC3
    Viewer --> UC6
    Viewer --> UC7
    Viewer --> UC8
    Viewer --> UC9
    Viewer --> UC10
    Viewer --> UC11
```

Admin-only use cases:

- Run Video Analysis
- Upload / Select Video for new analysis

Viewer use cases:

- View-only dashboard and reports

## 2. Class Diagram

```mermaid
classDiagram
    class TrafficVideoAnalyzer {
        +analyze(video_path, line_y, max_frames) AnalysisResult
        -_build_count_line(width, height, line_y)
        -_average_track_speed(tracks)
        -_save_event_evidence(...)
    }

    class YOLODetector {
        +detect(frame) list~Detection~
    }

    class SimpleIoUTracker {
        +update(detections, frame_index) list~Track~
    }

    class AnomalyDetector {
        +update(tracks, frame_index, fps) list~TrafficEvent~
    }

    class CongestionAnalyzer {
        +update(tracks) string
    }

    class LineCounter {
        +update(tracks) dict
    }

    class TrafficDatabase {
        +authenticate(username, password)
        +record_analysis_result(user_id, result, source_video)
        +dashboard_stats()
        +analysis_runs(limit)
        +behavior_events(limit)
        +report_rows(limit)
    }

    class AnalysisResult {
        +video_name
        +total_count
        +congestion_level
        +events
        +output_video
        +html_report
        +pdf_report
        +json_report
        +csv_report
    }

    class TrafficEvent {
        +event_type
        +track_id
        +class_name
        +frame_index
        +time_seconds
        +description
        +evidence_image
    }

    TrafficVideoAnalyzer --> YOLODetector
    TrafficVideoAnalyzer --> SimpleIoUTracker
    TrafficVideoAnalyzer --> AnomalyDetector
    TrafficVideoAnalyzer --> CongestionAnalyzer
    TrafficVideoAnalyzer --> LineCounter
    TrafficVideoAnalyzer --> AnalysisResult
    AnalysisResult --> TrafficEvent
    TrafficDatabase --> AnalysisResult
```

## 3. Sequence Diagram - Admin Runs Analysis

```mermaid
sequenceDiagram
    actor Admin
    participant WebApp
    participant Analyzer as TrafficVideoAnalyzer
    participant Detector as YOLOv8 Detector
    participant Tracker
    participant Behavior as Behavior Analysis
    participant Reports
    participant DB as SQLite Database

    Admin->>WebApp: Login
    WebApp->>DB: authenticate()
    DB-->>WebApp: user role = admin
    Admin->>WebApp: Select video and start analysis
    WebApp->>Analyzer: analyze(video_path)
    Analyzer->>Detector: detect(frame)
    Detector-->>Analyzer: detections
    Analyzer->>Tracker: update(detections)
    Tracker-->>Analyzer: tracks with IDs
    Analyzer->>Behavior: update(tracks over time)
    Behavior-->>Analyzer: events
    Analyzer->>Reports: generate HTML/PDF/CSV/JSON/video/evidence
    Reports-->>Analyzer: artifact paths
    WebApp->>DB: record_analysis_result()
    DB-->>WebApp: analysis_run_id
    WebApp-->>Admin: Analysis detail page
```

## 4. Sequence Diagram - Viewer Opens Reports

```mermaid
sequenceDiagram
    actor Viewer
    participant WebApp
    participant DB as SQLite Database
    participant Files as Report Files

    Viewer->>WebApp: Login
    WebApp->>DB: authenticate()
    DB-->>WebApp: user role = viewer
    Viewer->>WebApp: Open Reports page
    WebApp->>DB: report_rows()
    DB-->>WebApp: report list
    Viewer->>WebApp: Open report link
    WebApp->>Files: safe_project_path(report_path)
    Files-->>WebApp: file
    WebApp-->>Viewer: HTML/PDF/CSV/JSON report
```

## 5. Activity Diagram - Video Analysis

```mermaid
flowchart TD
    A[Start] --> B[Load video]
    B --> C{Video opened?}
    C -- No --> X[Raise error]
    C -- Yes --> D[Read frame]
    D --> E{Frame exists and max_frames not reached?}
    E -- No --> R[Release video writer]
    E -- Yes --> F[YOLOv8 detection]
    F --> G[Tracking]
    G --> H[Counting and congestion analysis]
    H --> I[Temporal behavior analysis]
    I --> J{New event?}
    J -- Yes --> K[Save evidence image]
    J -- No --> L[Draw annotated frame]
    K --> L
    L --> M[Write analyzed video frame]
    M --> D
    R --> N[Generate JSON / CSV / PDF / HTML]
    N --> O[Save SQLite record]
    O --> P[Show dashboard result]
    P --> Q[End]
```

## 6. State Diagram - Analysis Result

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Processing: Admin starts analysis
    Processing --> Normal: no risky event and not heavy congestion
    Processing --> Anormal: risky event or heavy congestion detected
    Normal --> Reported: reports generated
    Anormal --> EvidenceSaved: evidence image generated
    EvidenceSaved --> Reported: reports generated
    Reported --> Stored: saved to SQLite
    Stored --> [*]
```

## 7. Notes for Report

Use these diagrams in:

- Requirement Specification
- System Architecture
- Design
- Implementation Method
- Web Interface
- Database Design

Important explanation:

```text
The sequence and activity diagrams show that the system does not classify a single frame. It reads a sequence of frames, tracks objects over time, extracts temporal features, and only then makes the Normal / Anormal behavior decision.
```
