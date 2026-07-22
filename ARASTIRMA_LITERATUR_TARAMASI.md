# Araştırma ve Literatür Taraması

Proje adı:

```text
TrafficVision AI: Video Tabanlı Normal / Anormal Trafik Davranışı Analiz Sistemi
```

Bu doküman, bitirme raporunun **Bölüm 2: Literatür Tarama ve Pazar Araştırması** bölümü için hazırlanmıştır. Amaç, projenin yalnızca YOLO ile nesne tespiti yapan bir demo olmadığını; video içindeki hareketin zaman boyunca takip edilmesiyle normal/anormal trafik davranışı sınıflandırması yapan web tabanlı bir yapay zeka prototipi olduğunu akademik olarak açıklamaktır.

## Giriş

Trafik kameralarından elde edilen videolar, akıllı şehirler ve yol güvenliği çalışmaları için önemli bir veri kaynağıdır. Ancak tek kare üzerinden araç tespiti yapmak, trafik davranışını anlamak için yeterli değildir. Bu projede YOLOv8 yalnızca nesne tespiti katmanı olarak kullanılmış; tespit edilen nesneler takip edilerek hareket geçmişi, yoğunluk, durma davranışı, yön değişimi ve riskli yaklaşma gibi zamansal özellikler analiz edilmiştir.

Bu nedenle çalışmanın temel hedefi, kayıtlı trafik videolarını `Normal` veya `Anormal` trafik davranışı olarak sınıflandıran, karar sebebini açıklayan ve sonuçları dashboard/rapor olarak sunan bir yapay zeka prototipi geliştirmektir.

## Gelişme

Literatür taraması; nesne tespiti, çoklu nesne takibi, video anomali tespiti, trafik datasetleri, açık kaynak projeler, endüstriyel çözümler ve kullanılabilecek API/model seçenekleri üzerinden yapılandırılmıştır. Bu bölümde incelenen kaynaklar, projenin neden yalnızca YOLO çıktısı göstermediğini ve neden tracking + temporal analysis katmanlarına ihtiyaç duyduğunu destekler.

## 1. Anahtar Kelimeler

Temel anahtar kelimeler:

- smart traffic video analysis
- smart traffic video analytics
- intelligent traffic video analytics
- traffic behavior analysis
- traffic anomaly detection
- video-based traffic monitoring
- normal abnormal traffic behavior classification
- YOLOv8 traffic detection
- vehicle tracking
- multi-object tracking
- temporal feature extraction
- risky approach detection
- near-collision detection
- sudden stop detection
- wrong-way movement detection
- congestion analysis
- intelligent transportation systems
- video anomaly detection
- smart city traffic monitoring

Türkçe anahtar kelimeler:

- akıllı trafik video analizi
- trafik davranışı analizi
- normal/anormal trafik davranışı
- araç takibi
- zamansal özellik çıkarımı
- trafik anomali tespiti
- riskli yaklaşma tespiti
- ani duruş tespiti
- trafik yoğunluğu analizi

## 2. Literatür Taraması

Son yıllarda trafik video analizi çalışmaları yalnızca nesne tespitinden çıkıp takip, davranış analizi, anomali tespiti ve zamansal modelleme konularına yönelmiştir. Özellikle 2024 ve 2025 çalışmalarında video anomaly detection, multi-object tracking, trajectory-based analysis ve temporal feature extraction kavramları öne çıkmaktadır.

### Seçilmiş Akademik Kaynaklar

| Kaynak | Problem | Kullanılan yaklaşım | Dataset | Sınırlamalar / Not |
|---|---|---|---|---|
| Real-Time Vehicle Detection and Urban Traffic Behavior Analysis Based on UAV Traffic Videos on Mobile Devices, 2024 | UAV videolarından araç tespiti ve trafik davranış analizi | Derin öğrenme, nesne tespiti, takip, mobil uygulama | UAV trafik videoları | Mobil cihazlarda gerçek zamanlı çalışma donanım ve optimizasyon gerektirir. |
| uTRAND: Unsupervised Anomaly Detection in Traffic Trajectories, 2024 | Trafik yörüngelerinde anomali tespiti | Trajectory tabanlı, graph/patch yaklaşımı, unsupervised learning | Gerçek dünya trafik trajektörileri | Etiket ihtiyacını azaltır; ancak kamera ve sahne yapısına duyarlıdır. |
| MAVAD: Audio-Visual Dataset and Method for Anomaly Detection in Traffic Videos, 2024 | Trafik anomalilerini görsel ve işitsel veriden tespit etme | Cross-attention, audio-visual feature fusion | MAVAD | Ses verisi her trafik kamerasında bulunmayabilir. |
| Multi-object Tracking Review, 2025 | Video dizilerinde çoklu nesne takibi | MOT yöntemleri, deep learning tabanlı takip | Genel video/MOT datasetleri | Yoğun sahnelerde kimlik değişimi ve occlusion sorunları devam eder. |
| Vehicle Classification and Tracking Review, 2025 | Araç sınıflandırma ve takip yöntemleri | CNN, YOLO, Faster R-CNN, Kalman Filter, DeepSORT, LSTM | Çeşitli trafik datasetleri | CNN-LSTM gibi hibrit modeller temporal bilgi için daha güçlüdür ancak daha fazla veri ve eğitim gerektirir. |
| WTS: Pedestrian-Centric Traffic Video Dataset, 2024 | Trafik sahnelerinde ince taneli zamansal anlama | VideoLLM, spatial-temporal understanding | WTS | Çok modal ve açıklama tabanlı yapı daha yüksek hesaplama gerektirebilir. |
| Street Scene Video Anomaly Detection Dataset, 2024 | Normal/anormal video davranışı tespiti | Video anomaly detection benchmark | Street Scene | Genel video anomali datasetidir; doğrudan her trafik senaryosuna uymayabilir. |
| Overhead Traffic Anomalies Dataset, 2025 | Üstten kamera trafik anomalileri | YOLOv8 tespitleri, tracking/anomaly annotations | Overhead traffic camera data | Sabit kamera ve overhead bakış açısına odaklanır. |

### Literatürden Çıkan Sonuç

Literatür, trafik video analizinde üç aşamanın önemli olduğunu göstermektedir:

1. Nesne tespiti: Araç, yaya ve diğer trafik nesnelerinin bulunması.
2. Takip: Nesnelerin kareler boyunca aynı ID ile izlenmesi.
3. Zamansal davranış analizi: Hız değişimi, durma süresi, yön sapması, riskli yaklaşma ve yoğunluk değişimi gibi zaman bağlı özelliklerin çıkarılması.

Bu nedenle TrafficVision AI projesi, YOLOv8'i yalnızca ilk tespit aşaması olarak kullanır. Asıl katkı, takip edilen araç hareketlerinden zamansal özellik çıkarılması ve her videonun `Normal` veya `Anormal` olarak sınıflandırılmasıdır.

## 3. GitHub İncelemesi

İncelenen açık kaynak projelerde genellikle Python, OpenCV, YOLO, Flask/Streamlit, PyTorch veya TensorFlow kullanılmaktadır. Çoğu proje araç tespiti, araç sayımı veya trafik yoğunluğu analizi üzerine kuruludur. Daha güçlü projelerde tracking, dashboard, raporlama ve olay tabanlı analiz katmanları eklenmiştir.

İncelenen örnek bağlantılar:

- `VijayrajS/smart-traffic-analysis`
- `zeynepcol/AI-Traffic-Monitoring`
- `sk8thing/traffilyzer`
- `SadhnaMall-Codes/AI-Smart-Traffic-System`
- Kaggle traffic video dataset code örnekleri
- `open-mmlab` projeleri
- PaddleDetection
- DeepSORT
- ByteTrack
- NVIDIA DeepStream / Metropolis örnekleri
- Intel video analytics framework örnekleri
- Google Cloud Video Intelligence API örnekleri

### GitHub İncelemesinden Çıkan Karar

Bu projede açık kaynak projelerdeki yaygın yapı takip edilmiştir:

- Python tabanlı backend
- OpenCV ile video okuma/yazma
- YOLOv8 ile nesne tespiti
- Tracking ID mantığı
- SQLite ile kayıt tutma
- Flask ile web dashboard
- HTML/JSON/CSV/video rapor çıktıları

Fark olarak, proje yalnızca bounding box üretmekle kalmaz; `Normal / Anormal` trafik davranışı kararını, olay zamanını, sebebi ve kanıt görselini de üretir.

### Açık Kaynak Framework Değerlendirmesi

| Framework / Proje | Alan | Projeye Etkisi |
|---|---|---|
| OpenMMLab | Object detection, segmentation, tracking, deployment toolchains | Akademik ve endüstriyel computer vision pipeline'larının modüler kurulabileceğini gösterir. |
| PaddleDetection | Object detection, instance segmentation, multi-object tracking, keypoint detection | YOLO dışındaki endüstriyel detection/tracking araçlarının karşılaştırmalı olarak incelenmesini sağlar. |
| DeepSORT | Multi-object tracking | Daha kararlı takip ID'leri için gelecek çalışma seçeneğidir. |
| ByteTrack | Multi-object tracking | YOLO sonrası tracking katmanının güçlendirilebileceğini gösterir. |
| Google Cloud Video Intelligence API | Video object tracking, video annotation | Bulut tabanlı alternatif video analytics yaklaşımını gösterir. |
| NVIDIA Metropolis / DeepStream | Edge-to-cloud video analytics | Endüstride gerçek zamanlı video analytics pipeline'larının nasıl konumlandırıldığını gösterir. |
| Intel video analytics framework | FFmpeg, GStreamer, multi-hardware video analytics | Video işleme pipeline'ının donanım ve medya frameworkleriyle birlikte düşünülmesi gerektiğini gösterir. |

## 4. Uygulamalı İnceleme

Pratik örneklerde araştırmacılar ve geliştiriciler genellikle şu tip uygulamalar geliştirmiştir:

- Araç sayımı
- Şerit bazlı yoğunluk tahmini
- Kavşak gözlem sistemi
- Trafik ışığı optimizasyonu için araç yoğunluğu ölçümü
- Video yükleme ve analiz dashboard'u
- Nesne tespit sonuçlarının CSV/JSON olarak dışa aktarılması
- Kanıt görüntüsü kaydetme

Kaggle, Medium, GeeksforGeeks ve Analytics Vidhya gibi kaynaklarda örnek uygulamalar çoğunlukla YOLO/OpenCV ile araç tespiti ve sayım üzerinden ilerler. Bu proje, bu pratik çizgiyi genişleterek tracking ve temporal feature extraction ile davranış sınıflandırması ekler.

SportsCAD ve benzeri motion analysis yazılımları, video üzerinden hareketin zaman boyunca incelenmesinin yalnızca güvenlik veya trafik alanında değil; spor, eğitim, koçluk ve biyomekanik analizde de kullanıldığını gösterir. Bu örnekler, TrafficVision AI'nın temel fikrini destekler: video tek kare olarak değil, hareket dizisi olarak ele alınmalıdır.

## 5. Sektörel / Endüstriyel İnceleme

Endüstride video tabanlı trafik analiz sistemleri genellikle akıllı şehirler, yol güvenliği, trafik planlama, kavşak yönetimi ve otomatik veri toplama amacıyla kullanılmaktadır.

| Şirket / Platform | Kullanım Alanı | Projeye Etkisi |
|---|---|---|
| GoodVision | Otomatik trafik veri analitiği, model kalibrasyonu, trafik planlama | Dashboard ve raporlama fikrini güçlendirir. |
| DataFromSky | Drone veya sabit kamera kayıtlarından derin trafik analizi, trajectory-based analytics | Takip ve yörünge tabanlı analiz yaklaşımını destekler. |
| NVIDIA Metropolis | Edge-to-cloud video analytics platformu | Endüstride video analytics platformlarının nasıl konumlandığını gösterir. |
| Google Cloud Video Intelligence API | Video üzerinde object tracking ve annotation hizmetleri | API tabanlı video analizi yaklaşımını gösterir. |
| IntelliVision | Smart camera ve AI video analytics ürünleri | Sektörde gömülü/akıllı kamera kullanımını gösterir. |
| Intel Video Analytics Framework | FFmpeg/GStreamer tabanlı derin öğrenme video analytics framework yaklaşımı | Donanım destekli video pipeline fikrini destekler. |
| SportsCAD | Spor için video motion analysis yazılımı | Zaman, mesafe, hız ve hareket açıklama fikrinin farklı sektördeki pratik örneğidir. |

### Pazar Araştırması Sonucu

Pazar ürünleri yalnızca nesne tespiti sunmaz; kullanıcıya dashboard, rapor, olay geçmişi, veri tabanı ve izlenebilir çıktı sağlar. Bu nedenle TrafficVision AI'da web arayüzü, login, dataset sayfası, results sayfası, events sayfası ve evidence gallery eklenmiştir.

Bu incelemede özellikle NVIDIA Metropolis, Google Cloud Video Intelligence, Intel video analytics, IntelliVision ve SportsCAD örnekleri dikkate alınmıştır. Ortak sonuç şudur: başarılı video analytics ürünleri sadece modeli çalıştırmaz; video kaynağını yönetir, ara sonuçları saklar, zaman bilgisiyle olay üretir, kullanıcıya rapor ve görsel kanıt sunar.

## 6. Açık Erişimli Veri Setleri

Trafik davranışı ve video anomaly detection için kullanılabilecek dataset türleri:

| Dataset / Kaynak | İçerik | Projeye Uygunluğu |
|---|---|---|
| Kaggle highway / traffic video datasets | Kayıtlı trafik videoları | Prototip için küçük subset seçmeye uygundur. |
| DoTA | Trafik anomalileri, temporal/spatial/category annotations | Gelecek çalışma için güçlü anomaly dataset adayıdır. |
| TAD | Normal ve abnormal trafik anomaly klasörleri | Normal/anormal davranış sınıflandırması için uygundur. |
| Street Scene | Video anomaly detection benchmark | Genel anomali mantığını test etmek için kullanılabilir. |
| MAVAD | Audio-visual traffic anomaly dataset | Ses destekli anomaly detection için uygundur. |
| WTS | İnce taneli spatial-temporal trafik video anlama | Gelişmiş video understanding çalışmaları için uygundur. |
| Overhead Traffic Anomalies | Üstten kamera trafik anomali verisi | Riskli yaklaşma ve trajectory analizi için uygundur. |

Bu projede teslim kapsamı için küçük bir Kaggle subset kullanılmıştır. Tüm dataset'in indirilmesi ve eğitim yapılması hedeflenmemiştir. Amaç çalışan bir prototipte video analizi, tracking, temporal feature extraction, normal/anormal sınıflandırma ve web dashboard çıktısını göstermektir.

## 7. API İncelemesi

Bu alanda kullanılabilecek API ve servisler:

- Google Cloud Video Intelligence API: object tracking ve video annotation işlemleri.
- NVIDIA Metropolis: video analytics AI agent ve edge-to-cloud deployment yapısı.
- Roboflow API: dataset yönetimi, model eğitimi ve deployment.
- OpenCV API: video okuma, yazma, çizim, frame processing.
- Ultralytics YOLO API: nesne tespiti ve pretrained model kullanımı.

Bu projede bulut API yerine yerel çalışan bir yapı seçilmiştir. Böylece video dosyaları yerel kalır, teslim edilebilir kaynak kod bütünlüğü korunur ve internet bağlantısına bağımlılık azalır.

Bulut ve endüstri örnekleri yine de mimari kararları desteklemek için incelenmiştir:

- Google Cloud Video Intelligence API: hazır video object tracking ve annotation alternatifi.
- Google Vertex AI: özel image/video modelleri için veri hazırlama ve AutoML yaklaşımı.
- NVIDIA Metropolis: edge-to-cloud vision AI platformu ve video analytics agent yaklaşımı.
- Intel video analytics framework: FFmpeg/GStreamer ile donanım destekli pipeline yaklaşımı.
- IntelliVision: smart camera üzerinde gömülü AI video analytics örneği.

## 8. Önceden Eğitilmiş Modeller

Projede kullanılan temel model:

```text
YOLOv8n
```

Seçilme nedenleri:

- Hafif modeldir.
- CPU üzerinde demo için çalıştırılabilir.
- Araç sınıflarını tespit edebilir.
- OpenCV pipeline'ına kolay bağlanır.
- Bitirme projesi prototipi için yeterli hız/doğruluk dengesi sunar.

Alternatif modeller:

- YOLOv8s / YOLOv8m: daha yüksek doğruluk, daha fazla hesaplama maliyeti.
- Faster R-CNN: güçlü tespit, daha yavaş inference.
- SSD / MobileNet: hafif tespit modeli.
- DeepSORT / ByteTrack: daha güçlü tracking.
- CNN-LSTM: spatial + temporal davranış öğrenme.
- Transformer tabanlı video modelleri: güçlü video understanding, yüksek veri ve donanım ihtiyacı.

## 9. Uygun AI / ML / DL Algoritmaları

Bu problem alanında kullanılabilecek algoritmalar:

| Algoritma / Model | Uygunluk | Bu projedeki konum |
|---|---|---|
| YOLOv8 | Gerçek zamanlı nesne tespiti | Kullanıldı |
| Simple tracking / IoU tracking | Hafif takip | Kullanıldı |
| DeepSORT | Daha güçlü kimlik takibi | Gelecek çalışma |
| ByteTrack | Çoklu nesne takibi | Gelecek çalışma |
| Rule-based temporal analysis | Açıklanabilir davranış kuralları | Kullanıldı |
| CNN | Görsel özellik çıkarımı | YOLO içinde dolaylı olarak kullanılır |
| RNN / LSTM | Zaman serisi hareket analizi | Gelecek çalışma |
| Transformer / VideoLLM | Gelişmiş video anlama | Gelecek çalışma |
| Reinforcement Learning | Trafik ışığı optimizasyonu | Bu prototip kapsamı dışında |
| KNN / Logistic Regression | Basit özellik tabanlı sınıflandırma | Gelecek deney olarak uygulanabilir |

## Projenin Literatürdeki Yeri

TrafficVision AI şu noktaya konumlanır:

```text
Object Detection Project değil,
Video Tabanlı Trafik Davranışı Analiz Sistemi
```

Sistem akışı:

```text
Dataset
→ Video Analysis
→ YOLOv8 Detection
→ Tracking
→ Temporal Feature Extraction
→ Normal / Anormal Classification
→ Web Dashboard
→ Reports
```

## Sonuç / Özet

Literatür ve pratik örnekler, trafik video analizinde yalnızca bounding box üretmenin bitirme projesi için yeterli olmadığını göstermektedir. Güçlü bir proje; gerçek bir dataset, nesne tespiti, takip, zamansal özellik çıkarımı, davranış analizi, Normal/Anormal sınıflandırma ve görsel raporlama katmanlarını birlikte sunmalıdır.

TrafficVision AI bu gereksinimleri karşılamak için Kaggle tabanlı küçük bir video subset'i kullanır, YOLOv8'i ilk algılama katmanı olarak konumlandırır, araçları zaman boyunca takip eder, potansiyel riskli davranış olaylarını işaretler ve sonuçları dashboard, JSON, CSV, analiz videosu ve kanıt görüntüleriyle teslim edilebilir hale getirir.

## 10. APA Kaynakça

Bu kaynakça, literatür tarama raporunda APA 7 formatına yakın bir teslim taslağı olarak kullanılabilir. Akademik kaynaklar nesne tespiti, takip, video anomali tespiti, trafik anomali datasetleri ve pratik uygulama altyapısını kapsar.

1. Bewley, A., Ge, Z., Ott, L., Ramos, F., & Upcroft, B. (2016). Simple online and realtime tracking. In *2016 IEEE International Conference on Image Processing (ICIP)* (pp. 3464-3468). IEEE. https://doi.org/10.1109/ICIP.2016.7533003

2. Bochkovskiy, A., Wang, C.-Y., & Liao, H.-Y. M. (2020). YOLOv4: Optimal speed and accuracy of object detection. *arXiv*. https://arxiv.org/abs/2004.10934

3. Google Cloud. (2026). *Video Intelligence API documentation*. Google Cloud. https://cloud.google.com/video-intelligence/docs

4. Hasan, M., Choi, J., Neumann, J., Roy-Chowdhury, A. K., & Davis, L. S. (2016). Learning temporal regularity in video sequences. In *Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition*.

5. Kaggle. (2021). *Highway traffic videos dataset*. https://www.kaggle.com/datasets/aryashah2k/highway-traffic-videos-dataset

6. Liu, W., Luo, W., Lian, D., & Gao, S. (2018). Future frame prediction for anomaly detection: A new baseline. In *Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition*.

7. NVIDIA. (2026). *NVIDIA Metropolis: Intelligent video analytics and vision AI*. NVIDIA. https://www.nvidia.com/en-us/autonomous-machines/intelligent-video-analytics-platform/

8. OpenCV. (2026). *OpenCV VideoCapture class reference*. OpenCV Documentation. https://docs.opencv.org/

9. Pallets. (2026). *Flask documentation*. Pallets Projects. https://flask.palletsprojects.com/

10. Ramachandra, B., & Jones, M. J. (2020). Street Scene: A new dataset and evaluation protocol for video anomaly detection. In *Proceedings of the IEEE/CVF Winter Conference on Applications of Computer Vision* (pp. 2569-2578). https://doi.org/10.1109/WACV45572.2020.9093457

11. Redmon, J., Divvala, S., Girshick, R., & Farhadi, A. (2016). You only look once: Unified, real-time object detection. In *Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition* (pp. 779-788). https://doi.org/10.1109/CVPR.2016.91

12. Redmon, J., & Farhadi, A. (2018). YOLOv3: An incremental improvement. *arXiv*. https://arxiv.org/abs/1804.02767

13. SQLite Consortium. (2026). *SQLite documentation*. SQLite. https://www.sqlite.org/docs.html

14. Sultani, W., Chen, C., & Shah, M. (2018). Real-world anomaly detection in surveillance videos. In *Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition*.

15. Tran, H. M., & Hogg, D. (2017). Anomaly detection using a convolutional winner-take-all autoencoder. In *British Machine Vision Conference*.

16. Ultralytics. (2026). *Ultralytics YOLOv8 documentation*. Ultralytics. https://docs.ultralytics.com/models/yolov8/

17. Wojke, N., Bewley, A., & Paulus, D. (2017). Simple online and realtime tracking with a deep association metric. In *2017 IEEE International Conference on Image Processing (ICIP)* (pp. 3645-3649). IEEE. https://doi.org/10.1109/ICIP.2017.8296962

18. Yao, Y., Wang, X., Xu, M., Pu, Z., Wang, E., Atkins, E., & Crandall, D. (2020). When, where, and what? A new dataset for anomaly detection in driving videos. *arXiv*. https://arxiv.org/abs/2004.03044

19. Zhang, Y., Sun, P., Jiang, Y., Yu, D., Weng, F., Yuan, Z., Luo, P., Liu, W., & Wang, X. (2022). ByteTrack: Multi-object tracking by associating every detection box. In *Computer Vision - ECCV 2022*.

20. Zhu, P., Wen, L., Du, D., Bian, X., Fan, H., Hu, Q., & Ling, H. (2021). Detection and tracking meet drones challenge. *IEEE Transactions on Pattern Analysis and Machine Intelligence, 44*(11), 7380-7399.

21. OpenMMLab contributors. (2026). *OpenMMLab computer vision toolkits*. GitHub. https://github.com/open-mmlab

22. PaddlePaddle contributors. (2026). *PaddleDetection*. GitHub. https://github.com/PaddlePaddle/PaddleDetection

23. Alam, A., & Lee, Y.-K. (2020). TORNADO: Intermediate results orchestration based service-oriented data curation framework for intelligent video big data analytics in the cloud. *Sensors, 20*(12), 3581. https://doi.org/10.3390/s20123581

24. Almasoud, A. S., & Hussain, F. K. (2019). Intelligent video surveillance: A review through deep learning techniques for crowd analysis. *Journal of Big Data, 6*, Article 48. https://doi.org/10.1186/s40537-019-0212-5

25. Hu, C., Xue, G., Mei, L., Qi, L., Shao, J., Shang, Y., & Wang, J. (2017). Building an intelligent video and image analysis evaluation platform for public security. In *2017 14th IEEE International Conference on Advanced Video and Signal Based Surveillance (AVSS)*. IEEE. https://doi.org/10.1109/AVSS.2017.8078472

26. Intel. (2026). *Build a deep learning video analytics framework*. Intel Developer. https://www.intel.com/content/www/us/en/developer/videos/build-a-deep-learning-video-analytics-framework.html

27. IntelliVision. (2026). *AI-based video analytics software for smart cameras*. IntelliVision. https://www.intelli-vision.com/

28. IntelliVision. (2026). *License plate recognition*. IntelliVision. https://www.intelli-vision.com/license-plate-recognition/

29. Ostheimer, D., Lemay, S., Ghazal, M., Mayisela, D., Amer, A., & Dagba, P. F. (2006). A modular distributed video surveillance system over IP. In *2006 Canadian Conference on Electrical and Computer Engineering* (pp. 518-521). IEEE. https://doi.org/10.1109/CCECE.2006.277603

30. SportsCAD. (2026). *SportsCAD video motion analysis for sports*. SportsCAD. https://www.sportscad.com/

31. Uddin, M. A., Alam, A., Tu, N. A., Islam, M. S., & Lee, Y.-K. (2019). SIAT: A distributed video analytics framework for intelligent video surveillance. *Symmetry, 11*(7), 911. https://doi.org/10.3390/sym11070911

32. Google Cloud. (2026). *Video AI and intelligence*. Google Cloud. https://cloud.google.com/video-intelligence

33. Google Cloud. (2026). *Prepare image training data for classification*. Vertex AI Documentation. https://cloud.google.com/vertex-ai/docs/image-data/classification/prepare-data

34. NVIDIA. (2026). *Metropolis for developers*. NVIDIA Developer. https://developer.nvidia.com/metropolis
