# TrafficVision AI: Web-Based Intelligent Traffic Behavior Analysis System

## Ozet

Bu proje, kayitli trafik videolarindaki arac hareketlerini zaman boyunca takip ederek normal ve anormal trafik davranislarini siniflandiran web tabanli bir yapay zeka prototipidir. Sistem YOLOv8'i sadece nesne tespiti katmani olarak kullanir; asil davranis karari takip, zamansal ozellik cikarimi, olay analizi, kanit gorseli uretimi, SQLite veritabani kaydi ve dashboard raporlama katmanlari ile verilir.

## 1. Giris

Akilli trafik sistemlerinde video kaynaklari yaygin olarak kullanilmaktadir. Ancak tek karede arac tespiti, trafik davranisini anlamak icin yeterli degildir. Ani durus, ters yon hareketi, riskli yaklasma veya yogunluk artisi gibi olaylar zaman icinde ortaya cikar. Bu nedenle bu projede video, birbirinden bagimsiz kareler olarak degil, zamansal hareket dizisi olarak analiz edilmistir.

## 2. Problem Tanimi

Problem:

```text
Kayitli trafik videolarindan arac hareketlerini takip ederek potansiyel anormal veya riskli trafik davranislarini insan incelemesi icin isaretlemek.
```

Sistem resmi ihlal karari vermez. Sadece:

- normal / anormal davranis
- olay tipi
- zaman
- track ID
- kanit gorseli
- rapor

uretir.

## 3. Literatur Taramasi

Bu bolumde su kaynak gruplari ozetlenmelidir:

- YOLO ve real-time object detection
- DeepSORT / ByteTrack ve multi-object tracking
- video anomaly detection
- traffic anomaly datasets
- OpenMMLab ve PaddleDetection
- NVIDIA Metropolis, Google Video Intelligence, Intel video analytics, IntelliVision
- SportsCAD ve video motion analysis

Detailed source mapping:

```text
SOURCE_MAPPING_VIDEO_ANALYTICS.md
```

Video classification and temporal learning section:

```text
VIDEO_CLASSIFICATION_TEMPORAL_LEARNING_SECTION.md
```

APA references:

```text
ARASTIRMA_LITERATUR_TARAMASI.md
```

## 4. Kullanilan Veri Seti

Working dataset:

```text
Kaggle highway traffic videos dataset
```

Final defense dataset target:

```text
Main Dataset: DoTA
Supporting Dataset: CADP
Final subset: 15 clear videos
```

Local structure:

```text
dataset/raw_videos/
dataset/annotations/dataset_metadata.csv
dataset/annotations/clear_abnormal_dataset_metadata_template.csv
dataset/annotations/final_dota_cadp_15_subset_plan.csv
```

Defense sentence:

```text
Bu projede DoTA ve CADP veri setlerinden secilen kucuk ve aciklanabilir bir alt kume kullanilmistir. Veri setindeki videolar normal ve anormal olarak etiketlenmis, sistem bu videolar uzerinde tespit, takip, zamansal ozellik cikarimi ve davranis siniflandirmasi yapmistir.
```

## 5. Yontem

Pipeline:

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

## 6. Sistem Mimarisi

Architecture and diagrams:

```text
ARCHITECTURE_AND_FLOW_DIAGRAMS.md
UML_DIAGRAMS.md
```

Modules:

- `detector.py`: YOLOv8 detection
- `tracker.py`: simple IoU/center-distance tracking
- `counter.py`: line counting
- `congestion.py`: traffic density and motion
- `anomaly.py`: temporal event detection
- `reports.py`: HTML / PDF / JSON / CSV generation
- `database.py`: SQLite persistence
- `web_app.py`: Flask web dashboard

## 7. Model ve Algoritmalar

Detection:

```text
YOLOv8n pretrained model
```

Tracking:

```text
Simple IoU / center-distance tracker
```

Temporal behavior:

- movement history
- pixel speed
- stop duration
- direction displacement
- risky approach distance change
- active track count

Requirement specification:

```text
REQUIREMENT_SPECIFICATION.md
```

Detected event types:

- Wrong-way movement
- Sudden stop
- Near collision / risky approach
- Heavy congestion
- Relative high-speed movement

## 8. Uygulama Arayuzu

Web pages:

- Login
- Dashboard
- Dataset
- New Analysis
- Analysis Detail
- Events
- Reports

Roles:

- Admin: can run analysis
- Viewer: can view results and reports

Screenshots should be inserted from:

```text
dashboard_screenshots/
```

Screenshot checklist:

```text
FINAL_SCREENSHOTS_CHECKLIST.md
```

## 9. Deneysel Sonuclar

Insert final run outputs:

```text
reports/dataset_summary.csv
reports/dataset_dashboard.html
reports/*_report.pdf
outputs/*_analyzed.mp4
outputs/*_events/
```

Example result table:

| Video | Label | Classification | Reason | Events | Report |
|---|---|---|---|---:|---|
| smoke_test.mp4 | Normal | Normal | No abnormal temporal event detected | 0 | PDF/HTML/JSON/CSV |
| anormal_near_collision_001.mp4 | Anormal | Anormal | Near collision / risky approach | 1+ | PDF/HTML/JSON/CSV |

## 10. Sinirliliklar

- Speed is pixel/frame, not km/h.
- Wrong-way detection requires calibrated direction.
- Tracking can lose identity in occlusion.
- Rule-based anomaly detection is explainable but not learned from a large labeled anomaly dataset.
- Dataset video quality and camera angle affect accuracy.

## 11. Gelecek Calismalar

- Larger CADP/DoTA evaluation
- DeepSORT / ByteTrack integration
- lane-level behavior analysis
- camera calibration
- real-world speed estimation
- LSTM / Transformer temporal model
- richer anomaly classes

## 12. Sonuc

TrafficVision AI, sadece YOLO bounding box gosteren bir demo degildir. Sistem, dataset videolarini alip tespit, takip, zamansal ozellik cikarimi, davranis siniflandirma, kanit uretimi, veritabani kaydi ve web dashboard raporlamasina kadar tamamlanmis bir prototip sunar.

## Kaynakca

APA 7 references should be copied from:

```text
ARASTIRMA_LITERATUR_TARAMASI.md
```
