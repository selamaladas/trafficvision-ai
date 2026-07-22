# Source Mapping for Video Analytics Literature

Bu dosya, eklenen kaynaklarin raporda nerede kullanilacagini gosterir. Amac kaynak listesini rastgele linkler gibi degil, proje savunmasini destekleyen kanitlar gibi sunmaktir.

## Academic Review

| Source | Use in Report |
|---|---|
| Intelligent video surveillance: a review through deep learning techniques for crowd analysis | Video surveillance alaninda deep learning, crowd/video analysis ve akilli izleme sistemleri icin literatur destegi. |
| TORNADO | Cloud video big data analytics, intermediate results orchestration, service-oriented architecture. |
| SIAT | Distributed video analytics framework, real-time and batch intelligent video surveillance. |
| Building an Intelligent Video and Image Analysis Evaluation Platform for Public Security | Public security icin evaluation platform, dataset, metric ve evaluation tool ihtiyaci. |
| A Modular Distributed Video Surveillance System Over IP | IP tabanli moduler video surveillance mimarisi ve coklu video feed yaklasimi. |
| Framework for a Cloud-Based Multimedia Surveillance System | Cloud tabanli multimedia/video surveillance mimarisini desteklemek icin kullanilabilir. |

## GitHub / Open Source Review

| Source | Use in Report |
|---|---|
| OpenMMLab | End-to-end computer vision toolkit ekosistemi; detection, tracking, deployment. |
| PaddleDetection | Object detection, instance segmentation, multi-object tracking, keypoint detection alternatifi. |
| DeepSORT | Tracking layer icin klasik ve guclu gelecek-calisma alternatifi. |
| ByteTrack | YOLO ciktilari uzerinde tracking guclendirme alternatifi. |

## Sectoral / Industrial Review

| Source | Use in Report |
|---|---|
| NVIDIA Metropolis | Edge-to-cloud video analytics ve smart infrastructure platformu. |
| Intel video analytics framework | FFmpeg/GStreamer/donanım destekli deep learning video pipeline ornegi. |
| Google Cloud Video Intelligence | Bulut tabanli object tracking ve video annotation alternatifi. |
| Google Vertex AI image classification data preparation | Dataset hazirlama, label yapisi ve AutoML veri mantigi icin destek. |
| IntelliVision | Smart camera uzerinde embedded AI video analytics ve license plate recognition sektor ornegi. |
| SportsCAD | Video motion analysis'in trafik disi pratik uygulamasi; zaman, mesafe, hiz ve hareket aciklama fikri. |

## How These Sources Support TrafficVision AI

Bu kaynaklar projenin su iddiasini destekler:

```text
TrafficVision AI yalnizca YOLO bounding box gosteren bir demo degildir. Video kaynagini alip tespit, takip, zamansal ozellik cikarma, davranis siniflandirma, dashboard ve rapor katmanlarina ayiran moduler bir video analytics prototipidir.
```

En guclu baglanti:

- TORNADO ve SIAT: video analytics pipeline ve intermediate results fikri.
- OpenMMLab, PaddleDetection, DeepSORT, ByteTrack: detection + tracking ekosistemi.
- NVIDIA, Google, Intel, IntelliVision: endustri standardi video analytics platformlari.
- SportsCAD: motion analysis fikrinin baska bir sektorde nasil anlatildigi.

## Presentation Placement

Sunumda bu kaynaklar 3 slayta bolunebilir:

```text
Slide 1: Literature Review - Intelligent Video Surveillance
Slide 2: Framework and Tools - OpenMMLab, PaddleDetection, DeepSORT, ByteTrack
Slide 3: Sectoral Review - NVIDIA, Google Cloud, Intel, IntelliVision, SportsCAD
```

## Defense Sentence

```text
Literatur ve sektor incelemesi, basarili video analytics sistemlerinin sadece nesne tespitinden olusmadigini; video kaynagi, takip, ara sonuc yonetimi, olay analizi, dashboard ve raporlama katmanlarini birlikte kullandigini gostermektedir.
```
