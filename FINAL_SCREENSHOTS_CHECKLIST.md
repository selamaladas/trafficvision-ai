# Final Screenshots Checklist

Bu dosya, rapor ve PowerPoint icin alinmasi gereken ekran goruntulerini listeler.

## Screenshot Folder

Tum ekran goruntulerini buraya koy:

```text
dashboard_screenshots/
```

Onerilen dosya adlari:

```text
01_login_page.png
02_admin_dashboard.png
03_viewer_permission_blocked.png
04_dataset_page.png
05_analyze_page.png
06_analysis_detail.png
07_events_page.png
08_reports_page.png
09_pdf_report_open.png
10_evidence_image.png
11_analyzed_video.png
12_dataset_dashboard_html.png
```

## Required Screenshots

### 1. Login Page

Show:

- TrafficVision AI login
- admin / viewer account note

### 2. Admin Dashboard

Show:

- total videos / analysis runs
- detected objects
- behavior events
- Normal / Anormal counts
- SQLite table counts

### 3. Viewer Permission Blocked

Steps:

1. Login as `viewer / viewer123`
2. Try to open `/analyze`
3. Capture redirect or flash message:

```text
Bu islem icin admin yetkisi gerekir.
```

### 4. Dataset Page

Show:

- video names
- scenario
- label
- source
- Analyze button for admin

### 5. Analyze Page

Show:

- dataset video selector
- upload field
- confidence
- max frames
- wrong-way direction

### 6. Analysis Detail Page

Show:

- classification
- reason
- total objects
- event count
- congestion level
- links to HTML / PDF / JSON / CSV / analyzed video

### 7. Events Page

Show:

- event type
- time
- track ID
- risk level
- evidence link

### 8. Reports Page

Show:

- report type
- file path
- open links
- HTML / CSV / JSON / PDF / video rows

### 9. PDF Report

Open:

```text
reports/smoke_test_report.pdf
```

or final abnormal video PDF.

Show:

- video name
- classification
- reason
- artifacts

### 10. Evidence Image

Open any image from:

```text
outputs/*_events/
```

Show bounding boxes and event overlay if available.

### 11. Analyzed Video

Open:

```text
outputs/*_analyzed.mp4
```

Show:

- bounding boxes
- track IDs
- count line
- congestion text
- event label if present

### 12. Dataset HTML Dashboard

Open:

```text
reports/dataset_dashboard.html
```

Show:

- video cards
- Normal / Anormal diagnosis
- evidence gallery
- operations table

## Report Placement

Use screenshots in:

- Uygulama Arayuzu
- Deneysel Sonuclar
- Sistem Mimarisi
- Dashboard Ciktilari

## PPT Placement

Use screenshots in:

- Web Dashboard slide
- Results slide
- Normal / Anormal examples slide
- Evidence slide
