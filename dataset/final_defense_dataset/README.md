# Final Defense Dataset

This folder is reserved for the real final defense videos selected from DoTA and CADP.

Use the current Kaggle CCTV files only as a working demo. The final committee-facing dataset should contain visually clear clips that match the metadata labels.

## Required Split

```text
normal/              3 DoTA normal traffic videos
near_collision/      4 DoTA near-collision or risky-approach videos
accident/            3 CADP accident or crash videos
sudden_stop/         2 DoTA sudden-stop videos
high_relative_speed/ 2 DoTA high-relative-speed videos
```

## Metadata

```text
dataset/annotations/final_defense_dota_cadp_14_metadata.csv
```

## Validation

Run this before the final analysis:

```powershell
python scripts\validate_final_defense_dataset.py
```

The validator fails until all 14 final videos are placed with the exact filenames listed in the metadata file.

After validation passes, stage the selected videos into the analyzer input folder:

```powershell
python scripts\stage_final_defense_dataset.py
```

Then run:

```powershell
python main.py --dataset dataset\annotations\final_defense_dota_cadp_14_metadata.csv --max-frames 300
```
