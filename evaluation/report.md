# Crack segmentation - model comparison

Held-out test split (61 images, never used for training or tuning; same images for every model).

| Model | Precision | Recall | F1 | IoU (pooled) | IoU (mean/img) | F1 tol-3px | mAP@0.3 | mAP@0.5 | s/image | False-alarm rate |
|---|---|---|---|---|---|---|---|---|---|---|
| unet:models/unet_crack.pt | 0.805 | 0.772 | 0.788 | 0.65 | 0.661 | 0.892 | n/a | n/a | 0.57 | not measured |
| ml-hgb-pixel-1.0 (threshold 0.9) | 0.855 | 0.622 | 0.72 | 0.563 | 0.562 | 0.803 | 0.252 | 0.115 | 5.62 | not measured |
| yolo:models/damage.pt | 0.631 | 0.827 | 0.716 | 0.557 | 0.564 | 0.897 | 0.727 | 0.552 | 0.18 | not measured |
| opencv-baseline-1.0 | 0.898 | 0.547 | 0.68 | 0.515 | 0.539 | 0.778 | 0.402 | 0.159 | 0.18 | not measured |

Notes: mAP is instance-level on dilated masks (see scripts/map_metric.py); U-Net outputs no per-instance score, so it shows n/a. The crack datasets contain no crack-free images, so the false-alarm rate is only reported when `--negatives` is given.
Results come from one dataset; they do not guarantee the same performance on other buildings, cameras or lighting.