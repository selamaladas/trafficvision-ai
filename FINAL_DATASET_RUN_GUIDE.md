![alt text](image.png)# Final Dataset Run Guide

Bu dosya, final savunma icin guclu ve acik videolarla son analizin nasil hazirlanacagini anlatir.

## 0. Current Demo Dataset

Mevcut teslim edilebilir demo veri seti hazirlandi ve sadece proje klasorunde gercekten bulunan videolari kullanir. Bu set, sistemi calistirmak ve arayuz akisini gostermek icindir; final savunmada ana akademik veri seti olarak sunulmamali.

Ready dataset folder:

```text
dataset/ready_traffic_dataset/
```

Ready metadata:

```text
dataset/ready_traffic_dataset/annotations/ready_dataset_metadata.csv
dataset/annotations/dataset_metadata.csv
```

Current demo split:

```text
Total videos: 31
Normal CCTV videos: 28
Anormal demo videos: 3
```

Demo label policy:

```text
Kaggle CCTV highway videos = Normal traffic baseline
traffic_sample.mp4 = Anormal demo with relative speed / near collision evidence
opposite_direction_demo.mp4 = Anormal demo with visible risk evidence
wrong_way_demo.avi = Anormal demo with risky approach evidence
```

Important defense note:

```text
Normal CCTV videos are not labeled Anormal unless a clear visual risk case is intentionally used.
This avoids showing a normal road video while claiming it contains an abnormal event.
Use this set as pipeline demo only, not as the main final defense dataset.
```

## 0.1 Final Defense Dataset To Build

Final savunmada ana hikaye su olmalidir:

```text
Main Dataset: DoTA
Supporting Dataset: CADP
Current Kaggle CCTV videos: demo / pipeline proof only
```

Current status:

```text
Final defense videos are now staged: 14/14
CADP videos were downloaded from the official CADP YouTube annotation list.
Normal fallback videos include CADP/Kaggle CCTV clips.
DoTA official YouTube URLs were tested, but the sampled links were unavailable.
The full DoTA official archive is available through the large Google Drive release described in the DoTA README.
```

Final verified status on 2026-06-04:

```text
Validation: 14/14 videos ready
Final analysis command completed successfully
Reports regenerated from reports/dataset_summary.csv
SQLite latest runs synced from the final dataset summary
Live Analysis result page verified with final dataset video
```

Final behavior check:

```text
Normal videos: 3/3 with 0 behavior events
Anormal videos: 11/11 with behavior_events > 0
Total anormal behavior events: 40
No Anormal video remains with 0 evidence events
```

Important source note:

```text
Current local final subset uses real CADP accident/risk videos plus CADP/Kaggle normal fallback videos.
DoTA remains the planned primary academic dataset, but its full official archive is not locally downloaded because the public archive is very large and sampled YouTube links were unavailable.
Do not claim local DoTA video files are present unless the official DoTA archive is downloaded and staged.
```

Yeni final metadata dosyasi:

```text
dataset/annotations/final_defense_dota_cadp_14_metadata.csv
```

Final video klasorleri:

```text
dataset/final_defense_dataset/videos/normal/
dataset/final_defense_dataset/videos/near_collision/
dataset/final_defense_dataset/videos/accident/
dataset/final_defense_dataset/videos/sudden_stop/
dataset/final_defense_dataset/videos/high_relative_speed/
```

Required final split:

```text
3 normal traffic videos
4 near collision / risky approach videos
3 accident / crash videos
2 sudden stop videos
2 high relative speed videos
```

Final file names:

```text
normal_highway_01.mp4
normal_highway_02.mp4
normal_highway_03.mp4
dota_near_collision_01.mp4
dota_near_collision_02.mp4
dota_risky_approach_01.mp4
dota_risky_approach_02.mp4
cadp_accident_01.mp4
cadp_accident_02.mp4
cadp_accident_03.mp4
dota_sudden_stop_01.mp4
dota_sudden_stop_02.mp4
dota_high_relative_speed_01.mp4
dota_high_relative_speed_02.mp4
```

Before running final analysis, validate missing files:

```powershell
python scripts\validate_final_defense_dataset.py
```

When validation becomes `14/14`, stage the final videos into the analyzer input folder:

```powershell
python scripts\stage_final_defense_dataset.py
```

Then run the final DoTA/CADP subset:

```powershell
python main.py --dataset dataset\annotations\final_defense_dota_cadp_14_metadata.csv --max-frames 300
```

## 0.2 Committee-Facing Defense Flow

Savunmada odaklanilacak ana problem:

```text
Sistem trafik videolarini otomatik analiz eder; riskli ve anormal davranislari tespit eder, takip edilen araci belirler, karar gerekcesini aciklar ve kanit raporlari uretir.
```

Komiteye gosterilecek zincir:

```text
DoTA / CADP video
-> YOLO Detection
-> Tracking IDs
-> Temporal Feature Extraction
-> Behavior Analysis
-> Risk Assessment
-> Evidence Snapshot
-> HTML / PDF / CSV / JSON Reports
```

Final demo sirasinda her anormal video icin goster:

```text
Dataset: DoTA or CADP
Scenario: Near Collision / Accident / Sudden Stop / High Relative Speed
Vehicle ID: highlighted in red
Risk: HIGH
Reason: distance decreased, speed exceeded threshold, or collision evidence
Evidence: saved frame and report links
```

Secondary UI polish is not the priority now:

```text
Do not spend time on login colors, hover effects, extra animation, or sidebar cosmetics before the 14 final videos are ready.
```

## 1. Final Dataset Goal

Mevcut sistem calisiyor. Final sunum icin gerekli olan sey, goruntu olarak cok net anormal davranis ornekleridir:

```text
normal traffic
sudden stop
near collision
wrong-way movement
heavy congestion
relative high-speed / abnormal movement
```

Recommended final defense subset:

```text
15 clear-video subset
```

Ready local danger demo:

```text
opposite_direction_demo.mp4 = Anormal demo with wrong-way movement risk events
```

Recommended final savunma subset'i:

```text
DoTA: 3 normal traffic videos
DoTA: 4 near collision / risky approach videos
CADP: 3 accident / collision videos
DoTA: 2 sudden stop videos
DoTA: 2 high relative speed videos
```

Optional extension:

```text
20 clear videos = 5 normal + 5 near collision + 5 risky movement + 5 accident
```

Bu projede kalite sayidan daha onemlidir. 15 net video, yuzlerce belirsiz videodan daha guclu bir savunma etkisi verir.

## 2. Recommended Dataset Sources

Primary:

```text
DoTA
```

Reason:

```text
Normal/anormal trafik davranisi, traffic anomaly, abnormal driving events ve temporal event annotation hedefiyle dogrudan uyumludur.
```

Supporting:

```text
CADP
```

Reason:

```text
CCTV / traffic camera bakis acisina daha yakindir ve kaza/collision ornekleri gorsel olarak daha net gorunur.
```

Working pipeline proof:

```text
Kaggle highway traffic videos dataset
```

Reason:

```text
Mevcut pipeline'in dataset ile calistigini kanitlar, ancak her video anormal olayi net gostermeyebilir.
```

## 3. Folder Placement

Final videolari buraya koy:

```text
dataset/raw_videos/
```

Onerilen dosya adlari:

```text
normal_001.mp4
normal_002.mp4
normal_003.mp4
normal_004.mp4
normal_005.mp4
dota_abnormal_001.mp4
dota_abnormal_002.mp4
cadp_accident_001.mp4
opposite_direction_demo.mp4
```

## 4. Metadata File

Ana metadata dosyasi:

```text
dataset/annotations/dataset_metadata.csv
```

Clear-event template:

```text
dataset/annotations/clear_abnormal_dataset_metadata_template.csv
```

Final subset planning file:

```text
dataset/annotations/final_dota_cadp_15_subset_plan.csv
dataset/annotations/final_dota_cadp_subset_plan.csv
```

Final metadata minimum columns:

```text
video_name,scenario,label,description,line_y,max_frames,wrong_way_direction,source,kaggle_dataset
```

Recommended extra meaning in description:

```text
The video contains a clear sudden stop between 00:05 and 00:08.
The video contains a near-collision / risky approach event.
The video shows normal traffic flow without abnormal temporal movement.
```

## 5. Final Run Command

Run the full dataset:

```powershell
python main.py --dataset dataset\annotations\dataset_metadata.csv
```

For faster final demo:

```powershell
python main.py --dataset dataset\annotations\dataset_metadata.csv --max-frames 300
```

For wrong-way scenes, metadata should set:

```text
wrong_way_direction=up
wrong_way_direction=down
wrong_way_direction=left
wrong_way_direction=right
```

depending on the expected road direction.

## 6. Expected Outputs

After final run, check:

```text
reports/dataset_dashboard.html
reports/dataset_summary.csv
reports/*_dashboard.html
reports/*_report.json
reports/*_report.csv
reports/*_report.pdf
outputs/*_analyzed.mp4
outputs/*_preview.jpg
outputs/*_events/
database/trafficvision.db
```

Web result flow:

```text
Analizi Başlat
-> professional loading overlay with progress bar
-> /analysis/result/<run_id>
-> Live Video Analysis page
-> embedded /outputs/*_analyzed.mp4 player
-> AI Diagnosis Panel + Event Timeline + Evidence Gallery + Generated Reports
```

## 7. Quality Check

For each abnormal video, verify:

- classification is `Anormal`
- event count is greater than 0
- event reason is understandable
- evidence image exists
- analyzed video opens
- PDF / HTML / JSON / CSV report exists
- dashboard card explains the result without oral explanation

## 8. Defense Sentence

```text
Final savunmada mevcut Kaggle subset'i sistemin calisan pipeline'ini, CADP/DoTA tabanli secilen net subset ise anormal trafik davranisi orneklerini gostermek icin kullanilmistir.
```

Stronger answer:

```text
Trafik videolarindan olusan bir veri seti kullandik. YOLOv8 ile araclari tespit ettik, takip algoritmasi ile arac hareketlerini izledik, zamansal ozellikler cikardik, davranis analizi yaptik ve videolari normal/anormal olarak siniflandirdik. Sonuclari SQLite veritabanina kaydedip web tabanli dashboard ve raporlar uzerinden gosterdik.
```
