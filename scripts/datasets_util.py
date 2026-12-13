"""Tiny helpers to read (image, mask) pairs from DeepCrack-style folders: <split>_img / <split>_lab."""
import glob
from pathlib import Path

import cv2


def pairs(root, split):
    root = Path(root)
    out = []
    for p in sorted(glob.glob(str(root / f"{split}_img" / "*"))):
        stem = Path(p).stem
        labs = glob.glob(str(root / f"{split}_lab" / f"{stem}.*"))
        if labs:
            out.append((p, labs[0]))
    return out


def read(img_path, mask_path):
    return cv2.imread(img_path), cv2.imread(mask_path, 0) > 127


def images_in(folder):
    exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
    return sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in exts)
