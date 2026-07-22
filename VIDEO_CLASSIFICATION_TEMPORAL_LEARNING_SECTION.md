# Video Classification and Temporal Learning Section

This section can be inserted into the academic report under:

```text
Yontem
Model ve Algoritmalar
Literatur Taramasi
Sistem Mimarisi
```

## 1. Why Video Classification Is Different From Image Classification

Image classification usually makes a decision from a single image. Video classification is different because a video contains a sequence of frames. The meaning of an event often appears only when the motion across multiple frames is analyzed.

For traffic behavior analysis, a single frame cannot reliably answer:

- Did the vehicle stop suddenly?
- Did the vehicle move against traffic flow?
- Did two vehicles get closer over time?
- Did congestion increase?
- Did an object move unusually fast compared with the scene?

Therefore, the system must analyze temporal dependency.

Important report sentence:

```text
Sistem tek bir kareden karar vermez; araclarin zaman icindeki hareketlerini takip ederek davranis analizi yapar.
```

## 2. General Video Classification Pipeline

Typical deep learning video classification:

```text
Video
↓
Frame Extraction
↓
Feature Extraction with CNN
↓
Temporal Modeling with RNN / LSTM / Transformer
↓
Classification
```

In this structure:

- CNN extracts visual features from frames.
- LSTM / Transformer learns temporal patterns between frames.
- The classifier predicts an action or event class.

## 3. TrafficVision AI Pipeline

TrafficVision AI follows the same temporal idea, but uses an explainable prototype design:

```text
Traffic Video
↓
YOLOv8 Detection
↓
Object Tracking
↓
Temporal Feature Extraction
↓
Rule-Based Behavior Analysis
↓
Normal / Anormal Classification
↓
Evidence + Database + Dashboard
```

Comparison:

| General Video Classification | TrafficVision AI |
|---|---|
| Frame extraction | OpenCV video reading |
| CNN feature extraction | YOLOv8 object detection |
| Temporal model | Object tracking and motion history |
| Classification head | Rule-based Normal / Anormal decision |
| Output class | Traffic behavior class + reason + evidence |

## 4. Temporal Features Used in This Project

The project extracts temporal behavior indicators from tracked objects:

- object center history
- pixel displacement
- average pixel speed
- stop duration
- movement direction
- distance between tracked objects
- active track count
- congestion level over time

These features are used to detect:

- sudden stop
- wrong-way movement
- near collision / risky approach
- relative high-speed movement
- heavy congestion

## 5. Why Rule-Based Temporal Analysis Was Selected

For a graduation prototype, rule-based temporal analysis is useful because:

- it is explainable
- it works with a small dataset subset
- it does not require training a large temporal model
- each event can be connected to a reason and evidence image
- the dashboard can show why the system marked a video as Anormal

This is academically safer than claiming legal violation detection.

## 6. Future Deep Learning Extension

Future work can replace or support rule-based temporal analysis with:

- CNN + LSTM
- CNN + Transformer
- TimeSformer
- Video Vision Transformer
- trajectory-based anomaly detection
- Graph Neural Networks for object interactions

Future pipeline:

```text
Video
↓
Frame Extraction
↓
YOLO / CNN Features
↓
Tracklet Sequence
↓
Transformer / LSTM
↓
Traffic Anomaly Classification
```

## 7. Report Paragraph

Use this paragraph directly:

```text
Video classification differs from image classification because the decision depends on a sequence of frames rather than a single frame. In traffic behavior analysis, events such as sudden stop, wrong-way movement, near-collision risk, and congestion increase can only be understood by observing object motion over time. For this reason, TrafficVision AI uses YOLOv8 only as the first detection stage. After detection, the system tracks each object, extracts temporal motion features, applies behavior-analysis rules, and classifies the video as Normal or Anormal traffic behavior. This design follows the same logic as CNN + Transformer video classification pipelines, but implements an explainable rule-based temporal layer suitable for a graduation project prototype.
```

## 8. Turkish Report Paragraph

```text
Video siniflandirma, tek bir goruntuden karar veren klasik goruntu siniflandirmadan farklidir; cunku karar bir frame dizisi uzerinden verilir. Trafik davranisi analizinde ani durus, ters yon hareketi, riskli yaklasma ve yogunluk artisi gibi olaylar tek bir kareden anlasilamaz. Bu nedenle TrafficVision AI, YOLOv8'i yalnizca ilk nesne tespiti katmani olarak kullanir. Tespit edilen nesneler zaman boyunca takip edilir, hareket gecmisi uzerinden zamansal ozellikler cikarilir, davranis kurallari uygulanir ve video Normal veya Anormal trafik davranisi olarak siniflandirilir. Bu yapi, CNN + Transformer tabanli video siniflandirma yaklasimlariyla ayni zamansal mantigi takip eder; ancak bitirme projesi prototipi icin aciklanabilir kural tabanli bir davranis analizi katmani kullanir.
```

## 9. Golden Defense Link

If asked why the project is not just YOLO:

```text
YOLO detects objects in individual frames. The project contribution starts after YOLO: object tracking, temporal feature extraction, behavior analysis, Normal / Anormal classification, evidence generation, database storage, and dashboard reporting.
```
