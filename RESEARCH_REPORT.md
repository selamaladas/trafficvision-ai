# TrafficVision AI: Video Tabanlı Normal / Anormal Trafik Davranışı Analiz Sistemi

## Özet

Bu projede amaç, trafik videosundaki her olayı resmi ihlal olarak sınıflandırmak değildir. Sistem, YOLO ve takip çıktılarından hareket özellikleri çıkararak trafik davranışını normal veya anormal olarak değerlendirmeyi hedeflemektedir.

Bu aşamada veri setinin tamamı kullanılmamıştır. Prototip için veri setinden küçük bir alt küme seçilmiştir. Sistem bu videolardan hareket özellikleri çıkararak trafik davranışını normal veya anormal olarak sınıflandırmaktadır.

## Problem Tanımı

Klasik görüntü işleme sistemleri çoğu zaman sadece "karede araç var mı?" sorusuna cevap verir. Bu proje ise videodaki zaman bilgisini kullanarak "trafik içinde ne oluyor?" sorusuna cevap arar.

Sistem şu davranışları inceler:

- Trafik yoğunluğu artışı
- Potansiyel ters yön hareketi
- Potansiyel ani duruş
- Sahnedeki diğer araçlara göre anormal derecede hızlı hareket
- Potansiyel riskli yaklaşma veya near-collision göstergesi

Çıktı, hukuki karar veya ceza değildir. Sistem yalnızca insan incelemesi için potansiyel anormal trafik davranışı işaretler.

## Literatür Özeti

Trafik görüntü analizi çalışmalarında ilk adım genellikle nesne tespitidir. YOLO ailesi, gerçek zamanlı nesne tespiti için sık kullanılan bir yöntemdir ve trafik sahnelerinde araç, kamyon, otobüs, motosiklet, bisiklet ve yaya gibi sınıfları hızlı biçimde tespit edebilir.

Ancak tek karede nesne tespiti, trafik davranışını anlamak için yeterli değildir. Normal/anormal davranış, çoğu zaman birden fazla kare boyunca gelişen hareket değişimlerinden anlaşılır. Bu nedenle video tabanlı sistemlerde takip, zamansal özellik çıkarımı ve olay tabanlı analiz önemli hale gelir.

Bu projede YOLOv8 nesne tespiti için kullanılırken; takip ID'leri, piksel hareketi, araçlar arası mesafe değişimi, durma süresi ve yoğunluk seviyesi gibi zamansal özellikler davranış analizi için kullanılmıştır. Böylece sistem yalnızca "araç var" sonucunu değil, "bu video bölümü normal veya anormal trafik davranışı içeriyor" sonucunu üretir.

Ayrıntılı araştırma planı, GitHub incelemesi, pazar araştırması, dataset listesi, API değerlendirmesi ve model karşılaştırması `ARASTIRMA_LITERATUR_TARAMASI.md` dosyasında 9 adımlı formatta verilmiştir.

## Veri Seti

Prototip için küçük bir dataset subset'i kullanılmıştır. Tüm veri seti indirilmemiş ve işlenmemiştir. Bu tercih, hızlı çalışır prototip oluşturmak ve perşembe sunumu için anlaşılır sonuç göstermek amacıyla yapılmıştır.

Kullanılan kaynak:

```text
aryashah2k/highway-traffic-videos-dataset
```

Yerel proje yapısı:

```text
dataset/
├── raw_videos/
├── annotations/
│   └── dataset_metadata.csv
└── README_DATASET.md
```

Metadata dosyası her video için şu bilgileri tutar:

- Video adı
- Senaryo açıklaması
- Sayım çizgisi ayarı
- Maksimum kare sınırı
- Beklenen yön ayarı
- Veri kaynağı

## Yöntem

Projenin temel akışı şu şekildedir:

```text
Dataset
↓
Video Analysis
↓
YOLOv8 Detection
↓
Tracking
↓
Temporal Feature Extraction
↓
Normal / Anormal Classification
↓
Web Dashboard
↓
Reports
```

YOLOv8 sadece nesne tespiti için kullanılır. Projenin ana katkısı, YOLO çıktısından sonra gelen takip ve davranış analizi katmanıdır.

## Sistem Mimarisi

```text
Dataset Layer
↓
Detection Layer (YOLOv8)
↓
Tracking Layer
↓
Feature Extraction Layer
↓
Behavior Analysis Layer
↓
Normal / Anormal Classification Layer
↓
Reporting and Monitoring Console
```

Katmanların görevleri:

- Dataset Layer: Kayıtlı trafik videolarını ve metadata dosyasını sağlar.
- Detection Layer: YOLOv8 ile araç, otobüs, kamyon, motosiklet, bisiklet ve yaya tespiti yapar.
- Tracking Layer: Nesnelere takip ID'si verir ve hareket geçmişini tutar.
- Feature Extraction Layer: Araç sayısı, aktif takip sayısı, ortalama piksel hareketi, durma süresi ve yön değişimini çıkarır.
- Behavior Analysis Layer: Ani duruş, ters yön ve göreli yüksek hız gibi olayları işaretler.
- Classification Layer: Video davranışını Normal veya Anormal olarak sınıflandırır.
- Reporting Layer: HTML dashboard, JSON, CSV, analiz videosu ve kanıt kareleri üretir.

## Feature Extraction

Sistem her video için şu özellikleri çıkarır:

- Araç sayısı
- Sınıfa göre sayım
- Aktif takip edilen nesne sayısı
- Ortalama piksel hareketi
- Trafik yoğunluğu seviyesi
- Potansiyel ani duruş olayları
- Potansiyel ters yön hareketi
- Potansiyel göreli yüksek hız hareketi
- Potansiyel riskli yaklaşma
- Zaman çizelgesi üzerinde trafik değişimi

## Normal / Anormal Karar Mantığı

Normal trafik davranışı:

- Ters yön hareketi yok
- Ani duruş olayı yok
- Göreli yüksek hız olayı yok
- Riskli yaklaşma veya near-collision göstergesi yok
- Ağır yoğunluk yok
- Hareket akışı sahne içinde tutarlı

Anormal trafik davranışı:

- Potansiyel ters yön hareketi tespit edilirse
- Potansiyel ani duruş tespit edilirse
- Potansiyel göreli yüksek hız tespit edilirse
- Potansiyel riskli yaklaşma tespit edilirse
- Trafik yoğunluğu ağır seviyeye çıkarsa

Örnek çıktı:

```text
00:05 -> Traffic normal
00:12 -> Congestion increased
00:18 -> Potential wrong-way movement detected
00:27 -> Sudden stop behavior detected
00:34 -> Potential risky approach detected
```

## Dashboard Çıktıları

Sistem her video için şu çıktıları üretir:

- Web dashboard
- Login ekranı
- Dataset sayfası
- Results / history sayfası
- Events sayfası
- Analiz edilmiş video
- HTML dashboard
- JSON raporu
- CSV raporu
- Olay kanıt kareleri
- Dataset karşılaştırma dashboard'u

Dashboard'da gösterilen temel alanlar:

- Normal / Anormal kararı
- Karar nedeni
- Toplam araç sayımı
- Trafik durumu
- Potansiyel davranış olayları
- Zaman çizelgesi yoğunluğu
- Olay kanıt galerisi
- İşleme pipeline'ı

## Sunumda Gösterilecek Dosyalar

```text
reports/dataset_dashboard.html
reports/*_dashboard.html
outputs/*_analyzed.mp4
outputs/*_preview.jpg
reports/dataset_summary.csv
reports/*_report.json
reports/*_report.csv
```

## Güçlü Akademik Açıklama

Bu projede YOLO, yalnızca başlangıç nesne tespiti aşaması olarak kullanılmıştır. Sistem, tespit edilen nesneleri zaman içinde takip ederek hareket özellikleri çıkarır ve trafik davranışını normal veya anormal olarak sınıflandırır. Böylece çıktı sadece "araç tespiti" değil, zamana bağlı davranış ve olay analizidir.

Bu projede yalnızca görüntü tabanlı nesne tespiti yapılmamaktadır. Araç hareketleri zaman boyunca takip edilerek ani durma, riskli yaklaşma ve normal/anormal trafik davranışı gibi zamansal özellikler analiz edilmektedir.

Bu proje yalnızca YOLO ile nesne tespiti yapan bir demo değildir. Sistem, trafik videolarındaki araç hareketlerini zaman boyunca analiz ederek normal ve anormal trafik davranışlarını sınıflandırmayı amaçlayan web tabanlı bir yapay zeka prototipidir.

## Sınırlamalar

- Hız, gerçek km/s değil piksel/kare üzerinden hesaplanır.
- Ters yön analizi için beklenen yol yönünün doğru ayarlanması gerekir.
- Hafif takip algoritması yoğun örtüşmelerde ID kaybedebilir.
- Sistem resmi ihlal kararı vermez, yalnızca potansiyel davranış olayı işaretler.
- Prototip küçük bir subset üzerinde gösterilir.

## Gelecek Çalışmalar

- Daha büyük anomaly dataset ile değerlendirme
- SORT veya DeepSORT ile daha güçlü takip
- Şerit bazlı analiz
- Kamera kalibrasyonu ile gerçek hız tahmini
- LSTM veya temporal model ile öğrenmeye dayalı davranış sınıflandırması
