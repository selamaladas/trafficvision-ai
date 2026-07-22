# Final PowerPoint Outline

Recommended length: 10-14 slides.

## Slide 1 - Title

Title:

```text
TrafficVision AI
Web-Based Intelligent Traffic Behavior Analysis System
```

Subtitle:

```text
YOLOv8 + Tracking + Temporal Behavior Analysis + SQLite + Web Dashboard
```

## Slide 2 - Problem

Key message:

```text
Klasik sistemler sadece "karede arac var mi?" sorusuna cevap verir. Bu proje "trafikte zaman boyunca ne oluyor?" sorusuna cevap verir.
```

Show:

- object detection is not enough
- behavior requires temporal tracking
- output must be reviewable with evidence

## Slide 3 - Goal

System output:

- Normal / Anormal traffic behavior
- reason
- event time
- track ID
- evidence image
- analyzed video
- database record
- PDF / HTML / CSV / JSON reports

## Slide 4 - Dataset

Show:

- Kaggle highway dataset as working pipeline proof
- DoTA as the main final dataset
- CADP as the supporting accident dataset
- final subset strategy: 15 clear videos
- metadata.csv columns

Defense sentence:

```text
Bu projede DoTA ve CADP veri setlerinden secilen kucuk ve aciklanabilir bir alt kume kullanilmistir: 5 normal DoTA videosu, 5 anormal DoTA videosu ve 5 CADP kaza videosu.
```

## Slide 5 - Architecture

Diagram:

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
Normal / Anormal Classification
↓
Evidence Generation
↓
SQLite Database + Web Dashboard
```

Source file:

```text
ARCHITECTURE_AND_FLOW_DIAGRAMS.md
```

## Slide 6 - AI Pipeline

Explain modules:

- `detector.py`: YOLOv8 detection
- `tracker.py`: track IDs and motion history
- `anomaly.py`: temporal event rules
- `congestion.py`: congestion state
- `reports.py`: reports
- `web_app.py`: dashboard

## Slide 7 - Behavior Events

Detected events:

- Wrong-way movement
- Sudden stop
- Near collision risk
- Heavy congestion
- Relative high-speed movement
- Abnormal movement

Important wording:

```text
Sistem resmi ihlal karari vermez; potansiyel riskli veya anormal trafik davranisini insan incelemesi icin isaretler.
```

## Slide 8 - Web Dashboard

Use screenshots:

- Login
- Admin dashboard
- Dataset page
- Events page
- Reports page

Mention:

- Admin / Viewer roles
- SQLite-backed history

## Slide 9 - Database Design

Tables:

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

Message:

```text
Sonuclar sadece dosya olarak degil, veritabaninda izlenebilir kayitlar olarak tutulur.
```

## Slide 10 - Results

Show final dataset outputs:

- total videos
- total objects
- normal / anormal count
- event count
- example abnormal video
- example evidence image

Placeholder:

```text
Final CADP/DoTA subset results will be inserted after final dataset run.
```

## Slide 11 - Reports and Evidence

Show:

- HTML dashboard
- PDF report
- JSON report
- CSV report
- analyzed video
- evidence frame

## Slide 12 - Literature / Related Work

Use grouped sources:

- YOLO / object detection
- DeepSORT / ByteTrack / tracking
- video anomaly detection
- OpenMMLab / PaddleDetection
- NVIDIA Metropolis / Google Video Intelligence / Intel / IntelliVision
- SportsCAD motion analysis

Mention video classification:

```text
Video classification uses frame sequences and temporal learning. TrafficVision AI follows this idea through tracking and temporal behavior analysis.
```

## Slide 13 - Limitations

- speed is pixel-based, not km/h
- wrong-way needs calibrated direction
- current tracker can lose ID in occlusion
- rule-based behavior analysis
- final performance depends on video quality and camera angle

## Slide 14 - Future Work

- CADP / DoTA larger evaluation
- SORT / DeepSORT / ByteTrack integration
- lane-based analysis
- camera calibration for real speed
- temporal ML model such as LSTM / Transformer
- richer anomaly categories

## Golden Defense Sentence

```text
Bu proje yalnizca YOLO ile arac tespiti yapan bir demo degildir. Sistem, trafik videolarindaki arac hareketlerini zaman boyunca takip ederek normal ve anormal trafik davranislarini siniflandiran, sonuclari veritabanina kaydeden ve web tabanli dashboard uzerinden sunan butunlesik bir yapay zeka prototipidir.
```

Short answer if asked "Ne yaptiniz?":

```text
Trafik videolarindan olusan bir veri seti kullandik. YOLOv8 ile araclari tespit ettik, takip algoritmasi ile arac hareketlerini izledik, zamansal ozellikler cikardik, davranis analizi yaptik ve videolari normal/anormal olarak siniflandirdik. Sonuclari SQLite veritabanina kaydedip web tabanli dashboard ve raporlar uzerinden gosterdik.
```
