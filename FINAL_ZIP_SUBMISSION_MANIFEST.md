# Final ZIP Submission Manifest

Bu dosya, final teslim ZIP dosyasinda bulunmasi gereken icerigi listeler.

## ZIP Name

Recommended:

```text
TrafficVision_AI_Final_Submission.zip
```

## Required Project Files

Include:

```text
src/
scripts/
dataset/annotations/
database/
reports/
outputs/
videos/
main.py
pyproject.toml
requirements.txt
README.md
```

## Required Documentation

Include:

```text
WEB_BASED_TRAFFIC_BEHAVIOR_SYSTEM_SPEC.md
REQUIREMENT_SPECIFICATION.md
ARCHITECTURE_AND_FLOW_DIAGRAMS.md
UML_DIAGRAMS.md
VIDEO_CLASSIFICATION_TEMPORAL_LEARNING_SECTION.md
GRADUATION_PROJECT_DELIVERY_CHECKLIST.md
FINAL_DATASET_RUN_GUIDE.md
FINAL_SCREENSHOTS_CHECKLIST.md
FINAL_PRESENTATION_OUTLINE.md
FINAL_REPORT_TEMPLATE.md
DATASET_SELECTION_FOR_CLEAR_ABNORMAL_EVENTS.md
SOURCE_MAPPING_VIDEO_ANALYTICS.md
ARASTIRMA_LITERATUR_TARAMASI.md
RESEARCH_REPORT.md
PRESENTATION.md
```

## Required Result Samples

Include at least:

```text
reports/dataset_dashboard.html
reports/dataset_summary.csv
reports/smoke_test_report.pdf
reports/smoke_test_dashboard.html
reports/smoke_test_report.json
reports/smoke_test_report.csv
outputs/smoke_test_analyzed.mp4
outputs/smoke_test_preview.jpg
database/trafficvision.db
```

After final CADP/DoTA run, also include:

```text
reports/*_report.pdf
reports/*_dashboard.html
outputs/*_analyzed.mp4
outputs/*_events/
dashboard_screenshots/
```

## Dataset Handling

If videos are small:

```text
dataset/raw_videos/
```

If videos are large:

```text
dataset/raw_videos/README_DRIVE_LINK.txt
```

README_DRIVE_LINK.txt should contain:

```text
Google Drive link:
Dataset source:
Subset description:
File count:
```

## Do Not Include

Avoid unnecessary cache folders:

```text
__pycache__/
*.pyc
.history/
large unused zip files
```

Large optional files can be moved to Drive:

```text
dataset/kaggle_cache/
link_ogr_no.zip
```

## Final Verification Before ZIP

Run:

```powershell
python -m compileall src
python main.py --dataset dataset\annotations\dataset_metadata.csv --max-frames 300
```

Start web dashboard:

```powershell
python -m traffic_ai.web_app
```

Open:

```text
http://127.0.0.1:8501/login
```

Accounts:

```text
admin / admin123
viewer / viewer123
```

## Final Defense Package

Submit:

```text
TrafficVision_AI_Final_Submission.zip
final_report.pdf
presentation.pptx
dashboard_screenshots/
Drive link if video files are too large
```
