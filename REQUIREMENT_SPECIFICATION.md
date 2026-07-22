# Requirement Specification

Project:

```text
TrafficVision AI: Web-Based Intelligent Traffic Behavior Analysis System
```

## 1. Purpose

The system analyzes recorded traffic videos and classifies traffic behavior as `Normal` or `Anormal`. It does not issue official legal violations. It detects potential abnormal or risky traffic behavior and stores evidence for human review.

## 2. Scope

The system covers:

- dataset-based recorded video analysis
- YOLOv8 object detection
- object tracking
- temporal feature extraction
- traffic behavior event detection
- Normal / Anormal classification
- evidence image generation
- SQLite-backed result storage
- web dashboard and reports

The system does not cover:

- real-time traffic law enforcement
- official ticket or penalty decision
- calibrated legal speed measurement in km/h
- full smart-city deployment

## 3. Functional Requirements

| ID | Requirement | Description | Priority |
|---|---|---|---|
| FR-01 | User login | The system shall allow users to log in with username and password. | High |
| FR-02 | Role-based access | The system shall support Admin and Viewer roles. | High |
| FR-03 | Admin analysis permission | Admin users shall be able to run new video analyses. | High |
| FR-04 | Viewer read-only access | Viewer users shall be able to view dashboards, events, reports, and datasets only. | High |
| FR-05 | Dataset metadata loading | The system shall read video metadata from `dataset/annotations/dataset_metadata.csv`. | High |
| FR-06 | Dataset page | The system shall display dataset videos, labels, scenarios, and sources. | High |
| FR-07 | Video upload / selection | Admin users shall select a dataset video or upload a video for analysis. | High |
| FR-08 | Object detection | The system shall detect traffic objects using YOLOv8. | High |
| FR-09 | Object tracking | The system shall assign track IDs and follow objects over time. | High |
| FR-10 | Temporal feature extraction | The system shall extract movement history, pixel speed, stop duration, active tracks, and direction displacement. | High |
| FR-11 | Behavior analysis | The system shall detect potential wrong-way movement, sudden stop, risky approach, heavy congestion, and relative high-speed movement. | High |
| FR-12 | Normal / Anormal classification | The system shall classify each video as Normal or Anormal based on detected events and congestion. | High |
| FR-13 | Evidence generation | The system shall save evidence images for detected behavior events. | High |
| FR-14 | Analyzed video generation | The system shall export annotated video with bounding boxes, track IDs, count line, and live metrics. | High |
| FR-15 | Report generation | The system shall generate HTML, PDF, CSV, and JSON reports. | High |
| FR-16 | Database persistence | The system shall store users, videos, analysis runs, detected objects, behavior events, evidence images, reports, and login events in SQLite. | High |
| FR-17 | Dashboard summary | The system shall display total analyses, detected objects, events, Normal count, and Anormal count. | High |
| FR-18 | Events page | The system shall list event type, event time, track ID, risk level, description, and evidence image. | High |
| FR-19 | Reports page | The system shall list generated reports and links to open them. | Medium |
| FR-20 | Analysis detail page | The system shall show classification, reason, total count, event count, congestion, preview, evidence gallery, and report links. | High |

## 4. Nonfunctional Requirements

| ID | Requirement | Description |
|---|---|---|
| NFR-01 | Performance | The prototype should process small dataset subsets within a practical demo time by supporting `--max-frames`. |
| NFR-02 | Security | Passwords shall be stored as salted PBKDF2 hashes, not plain text. |
| NFR-03 | Access control | Admin-only actions shall be protected from Viewer users. |
| NFR-04 | Usability | The dashboard shall be understandable without reading terminal output. |
| NFR-05 | Reliability | Analysis results shall be saved to files and SQLite so they can be reviewed later. |
| NFR-06 | Maintainability | The code shall be modular: detector, tracker, anomaly, reports, database, and web app. |
| NFR-07 | Portability | The project shall run locally on Windows with Python and required dependencies. |
| NFR-08 | Scalability | The system design shall allow future integration of DeepSORT, ByteTrack, CADP, DoTA, or larger datasets. |
| NFR-09 | Explainability | Each Anormal decision shall include a reason and evidence when available. |
| NFR-10 | Data integrity | Generated reports and database records shall keep links to the same analysis run. |

## 5. Data Requirements

| Data Type | Description | Location |
|---|---|---|
| Traffic videos | Recorded road videos used for analysis. | `dataset/raw_videos/`, `videos/`, `uploads/` |
| Metadata CSV | Video labels, scenarios, sources, frame limits, and direction settings. | `dataset/annotations/dataset_metadata.csv` |
| Clear abnormal metadata template | Extended template for CADP/DoTA abnormal-event subset. | `dataset/annotations/clear_abnormal_dataset_metadata_template.csv` |
| YOLO model | Pretrained object detection model. | `yolov8n.pt` |
| Analysis outputs | Annotated videos and preview images. | `outputs/` |
| Evidence images | Event-level visual evidence. | `outputs/*_events/` |
| Reports | HTML, PDF, JSON, and CSV outputs. | `reports/` |
| SQLite database | Persistent users, analyses, events, reports, evidence, and logins. | `database/trafficvision.db` |

## 6. User Requirements

### Admin User

The Admin user must be able to:

- log in
- view dashboard
- view dataset
- run new video analysis
- upload or select videos
- inspect analysis details
- view events
- open evidence images
- open generated reports
- access PDF / HTML / CSV / JSON outputs

Default account:

```text
admin / admin123
```

### Viewer User

The Viewer user must be able to:

- log in
- view dashboard
- view dataset
- view analysis history
- view events
- open reports and evidence

The Viewer user must not be able to:

- run new analysis
- upload new videos

Default account:

```text
viewer / viewer123
```

## 7. UI Requirements

| Page | Required Content |
|---|---|
| Login Page | Username, password, login action, account hint. |
| Dashboard | Summary cards, Normal / Anormal counts, latest analyses, SQLite table counts, login audit. |
| Dataset Page | Video name, scenario, label, source, max frames, analyze action for Admin. |
| New Analysis Page | Dataset video selector, upload field, line-y, max frames, confidence, wrong-way direction. |
| Analysis Detail Page | Classification, reason, object count, event count, congestion, preview, evidence, report links. |
| Events Page | Event type, time, track ID, risk level, description, evidence link. |
| Reports Page | Report type, path, open link, created time. |
| Evidence Gallery | Evidence images connected to behavior events. |

## 8. Design Requirements

The system design shall follow a layered architecture:

```text
Dataset Layer
Detection Layer
Tracking Layer
Temporal Feature Extraction Layer
Behavior Analysis Layer
Classification Layer
Evidence and Reporting Layer
Database Layer
Web Dashboard Layer
```

The dashboard should present results in a way that the project can be understood without terminal explanation.

## 9. Acceptance Criteria

The project is accepted as complete when:

- Admin can run analysis.
- Viewer cannot run analysis.
- Video analysis generates annotated video.
- Normal / Anormal classification is visible.
- Events include type, time, track ID, risk, and evidence when available.
- HTML / PDF / CSV / JSON reports are generated.
- SQLite contains analysis and report records.
- Dashboard displays summary metrics.
- Final report includes requirements, architecture, UML, dataset, method, screenshots, results, limitations, and APA references.
