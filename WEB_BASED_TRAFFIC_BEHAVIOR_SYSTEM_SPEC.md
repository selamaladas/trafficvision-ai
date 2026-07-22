# Web-Based Intelligent Traffic Behavior Analysis System

Bu dosya, TrafficVision AI projesinin hedef sistem tanimini ve mevcut uygulama ile iliskisini ozetler.

## 1. Goal

Sistem yalnizca arac tespiti yapmaz. Her video icin su bilgileri uretir:

- Normal veya Anormal trafik davranisi
- risk / anormallik sebebi
- olay zamani
- ilgili track ID
- kanit gorseli
- analiz edilmis video
- HTML / CSV / JSON raporu
- PDF raporu
- SQLite veritabani kaydi

Golden defense sentence:

```text
Bu proje yalnizca YOLO ile arac tespiti yapan bir demo degildir. Sistem, trafik videolarindaki arac hareketlerini zaman boyunca takip ederek normal ve anormal trafik davranislarini siniflandiran, sonuclari veritabanina kaydeden ve web tabanli dashboard uzerinden sunan butunlesik bir yapay zeka prototipidir.
```

## 2. AI Pipeline

```text
Dataset Video
↓
YOLOv8 Detection
↓
Tracking
↓
Temporal Feature Extraction
↓
Behavior Analysis
↓
Normal / Abnormal Classification
↓
Evidence Generation
↓
Database + Dashboard
```

Detected behavior events:

- Wrong-way movement
- Sudden stop
- Near collision risk
- Heavy congestion
- Relative high-speed movement
- Abnormal movement

## 3. Dataset Requirement

Recommended sources:

- Kaggle Highway Traffic Videos
- CADP for clear CCTV-like abnormal events
- DoTA for academic traffic anomaly annotations

Target subset:

```text
20-50 videos
normal + abnormal balance
clear metadata.csv labels
```

Required metadata columns:

```text
video_name
label
scenario
source
description
```

Extended clear-event metadata template:

```text
dataset/annotations/clear_abnormal_dataset_metadata_template.csv
```

## 4. Web Interface

Implemented / target pages:

- Login Page: username/password and role field
- Admin account: can run new analyses
- Viewer account: can inspect dashboard, reports, events, and dataset in view-only mode
- Dashboard: totals, normal/anormal, event counts, latest analyses
- Dataset Page: dataset rows and analyze button
- Analysis Detail Page: classification, reason, evidence, analyzed video, reports
- Events Page: event type, time, track ID, risk level, evidence
- Reports Page: HTML / CSV / JSON / video / preview artifact links

## 5. SQLite Database

Required tables:

```text
users
videos
analysis_runs
detected_objects
behavior_events
evidence_images
reports
login_events
```

Current implementation stores the core result in `analysis_runs` and now also expands child data into the dedicated tables above.

## 6. Required Per-Video Output

Example:

```text
Video: traffic_01.mp4
Classification: Anormal Traffic Behavior
Reason: Sudden stop + near collision risk
Total vehicles: 42
Events: 3
Risk level: High
Evidence: saved images
Analyzed video: available
Report: HTML / CSV / JSON / PDF generated
Database: saved
```

## 7. Academic Report Chapters

```text
Giris
Problem Tanimi
Literatur Taramasi
Kullanilan Veri Seti
Yontem
Sistem Mimarisi
Model ve Algoritmalar
Uygulama Arayuzu
Deneysel Sonuclar
Sinirliliklar
Gelecek Calismalar
Kaynakca APA 7
```

## 8. Implementation Plan

```text
Phase 1: YOLO + Tracking
Phase 2: Dataset + metadata.csv
Phase 3: Normal / Abnormal classification
Phase 4: SQLite result persistence
Phase 5: Web dashboard + login
Phase 6: Evidence gallery
Phase 7: PDF / HTML / CSV / JSON reports
Phase 8: Academic report and presentation
```

## 9. Important Wording

Do not say:

```text
The system issues official traffic violations.
```

Say:

```text
The system detects potential abnormal or risky traffic behavior for human review.
```
