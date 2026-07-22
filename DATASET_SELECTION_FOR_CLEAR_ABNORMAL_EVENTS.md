# Dataset Selection for Clear Abnormal Traffic Events

Bu dosya, TrafficVision AI projesinin "kendini anlatan" bir bitirme projesi gibi sunulmasi icin hangi dataset'in secilmesi gerektigini aciklar. Amac sadece arac tespiti yapmak degil; her videoda normal/anormal trafik davranisini, olay sebebini ve kanit goruntusunu acik gostermektir.

## Why the Current Dataset Is Not Enough Alone

Mevcut Kaggle highway subset'i proje pipeline'ini gostermek icin uygundur:

```text
Dataset -> YOLO -> Tracking -> Temporal Features -> Dashboard
```

Ancak bu subset cogu zaman normal veya belirsiz trafik akisindan olusur. Bu nedenle doktoraya/sunuma gore "anormal davranis cok net gorunuyor" etkisini her videoda vermez.

Savunma icin daha guclu dataset su ozelliklere sahip olmalidir:

- gercek trafik videosu
- birden fazla video
- net anormal olaylar
- temporal annotation veya en azindan olay baslangic/bitis bilgisi
- olay tipi etiketi
- dashboard'a yazilabilecek acik neden

## Best Dataset Choice

### 1. DoTA - Main Dataset for Traffic Anomaly Behavior

Recommended priority: `1`

Why it fits:

- Projenin ana hedefi olan Normal / Anormal Traffic Behavior Analysis ile dogrudan uyumludur.
- Traffic anomaly, abnormal driving events, action recognition, online action detection ve video-based anomaly detection baglaminda savunulabilir.
- Raw videos ve annotation yapisi; anomaly type, anomaly object ve tracking ID gibi aciklanabilir bilgi alanlariyla davranis analizini destekler.
- Collision, near collision, out-of-control motion, wrong-way / abnormal movement ve risky traffic behavior gibi olaylar icin daha uygun akademik cerceve sunar.

Limitation:

- Dashcam / ego-camera bakis acisi agirliklidir.
- Indirme boyutu buyuktur.

Use it for:

- accident
- collision
- out-of-control motion
- obstacle / unusual behavior
- temporal anomaly detection

Project sentence:

```text
Bu projede ana veri seti olarak DoTA kullanilacaktir. DoTA, trafik videolarinda normal ve anormal davranislarin analiz edilmesi icin uygun bir veri setidir. Prototip asamasinda veri setinin tamami yerine, farkli olay turlerini temsil eden kucuk ve aciklanabilir bir alt kume kullanilacaktir.
```

### 2. CADP - Supporting Dataset for Clear Accident Examples

Recommended priority: `2`

Why it fits this project:

- CCTV / traffic camera bakis acisina yakindir.
- Trafik kazasi ve riskli olaylar daha gorunurdur.
- Accident detection / accident forecasting gosterimleri icin gucludur.
- CADP paper/project page reports 230 traffic-camera videos and 1,416 accident segments, so it is strong for clear accident examples.
- Dashboard'da "impact moment", "collision", "pedestrian risk", "vehicle crash" gibi olaylar acik anlatilabilir.

Use it for:

- collision / accident
- risky approach
- near collision
- sudden stop before impact
- abnormal traffic behavior

Project sentence:

```text
CADP dataset, DoTA'yi destekleyen net kaza ve CCTV trafik kamerasi ornekleri sagladigi icin gorsel savunma kalitesini artirmak amaciyla kullanilacaktir.
```

### 3. DADA-2000 - Best for Accident Prediction / Driver Attention

Recommended priority: `3`

Why it fits:

- 2,000 accident video clips vardir.
- 54 accident type barindirir.
- Accident prediction ve attention odakli calismalar icin gucludur.

Limitation:

- Daha cok dashcam / driver-attention odaklidir.
- Dashboard'da CCTV gibi gorunmeyebilir.

Use it for:

- accident anticipation
- sudden abnormal movement
- pre-crash temporal explanation

### 4. TU-DAT - New Roadside Accident Dataset

Recommended priority: `4`

Why it fits:

- Roadside camera ve kaza senaryolarina odaklanir.
- Gercek ve simule trafik olaylarini birlestirir.
- Modern ve guclu bir kaynak olarak literaturde kullanilabilir.

Limitation:

- Yeni oldugu icin erisim/format hazirligi daha fazla zaman alabilir.

## Datasets Not Recommended as the Starting Point

### BDD100K

BDD100K is not the best starting dataset for this project. It is very large and academically strong for autonomous-driving perception and multitask learning, but it is broader than this project's final goal.

Reason:

- BDD100K focuses on general driving-scene perception.
- It is useful for detection, segmentation, lanes, tracking, and multitask learning.
- It is not primarily designed around explicit traffic anomaly / abnormal event labels.
- It would add dataset size and preparation complexity without giving the clearest defense examples.

Use only if the project later expands toward autonomous-driving perception tasks.

### DAD / Driver Anomaly Datasets

DAD-style datasets are also not the best starting point for the current version.

Reason:

- They are more related to driver anomaly, driver behavior, or dashcam/driver-attention analysis.
- The current project is framed as normal/anormal traffic behavior analysis from traffic videos, not driver-state analysis.
- DoTA and CADP match the defense story more directly.

Use only as future work if the project adds driver-attention or accident-anticipation modules.

## Final Recommendation

Bu proje icin en mantikli secim:

```text
Main dataset for defense: DoTA
Supporting dataset for accident examples: CADP
Current working demo dataset: Kaggle highway subset
```

Neden:

- DoTA normal/anormal trafik davranisi ve anomaly detection hedefiyle daha dogrudan uyumludur.
- CADP net kaza ve CCTV ornekleriyle gorsel kanit gucunu artirir.
- Mevcut Kaggle subset pipeline'in zaten calistigini kanitlar.

## Final Clear Subset Design

Sunum icin tum dataset gerekli degil. En iyi teslim sekli az sayida ama cok net videodan olusan 20 videoluk temiz bir subset'tir:

```text
5 Normal traffic videos
5 Near-collision videos
5 Risky movement / sudden stop videos
5 Accident / collision videos
```

Bu dagilim 300 belirsiz videodan daha gucludur, cunku her video dashboard'da acik bir olay kategorisi ve kanit goruntusuyle anlatilabilir.

Her video icin metadata dosyasinda su bilgiler olmali:

- `video_name`
- `label`: Normal veya Anormal
- `event_type`
- `event_start_sec`
- `event_end_sec`
- `expected_behavior`
- `abnormal_reason`
- `dashboard_title`
- `dashboard_explanation`
- `source`
- `dataset_name`

## Dashboard Must Explain the Video by Itself

Dashboard kartinda su metinler gorunmeli:

```text
Class: Anormal
Reason: Potential risky approach before collision
Time: 00:06 - 00:09
Evidence: saved event frame
System finding: vehicles moved closer over consecutive frames and one object stopped suddenly
```

Böylece sunumda uzun aciklama gerekmez. Proje kendi hikayesini anlatir.

## Important Wording

Use this:

```text
Potential abnormal / risky traffic behavior
```

Avoid this:

```text
Official traffic violation
```

Reason:

Sistem hukuki karar vermez; sadece insan incelemesi icin potansiyel riskli veya anormal davranisi isaretler.

## Dataset Folder Target

Yeni hedef yapi:

```text
dataset/
  raw_videos/
    normal_001.mp4
    anormal_near_collision_001.mp4
    anormal_risky_movement_001.mp4
    anormal_accident_001.mp4
  annotations/
    dataset_metadata.csv
    clear_abnormal_dataset_metadata_template.csv
    final_dota_cadp_subset_plan.csv
  source_dota.json
  source_cadp.json
```

## Source References

```text
DoTA official repository: https://github.com/MoonBlvd/Detection-of-Traffic-Anomaly
CADP project page: https://ankitshah009.github.io/accident_forecasting_traffic_camera.html
CADP paper: https://arxiv.org/abs/1809.05782
BDD100K official repository: https://github.com/bdd100k/bdd100k
```

## Defense Sentence

```text
Bu projede mevcut Kaggle subset'i sistemin calisan pipeline'ini gostermek icin kullanilmistir. Ana final veri seti olarak DoTA secilecek, CADP ise net kaza ve CCTV ornekleri icin destekleyici veri seti olarak kullanilacaktir.
```
