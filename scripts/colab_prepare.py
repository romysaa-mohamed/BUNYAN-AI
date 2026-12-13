"""Turn whatever folders you downloaded into the layouts our training scripts need.

    python -m scripts.colab_prepare scan   <folder>                    # what is in this folder?
    python -m scripts.colab_prepare crack  <folder> [<folder> ...]     # image+mask datasets -> data/datasets/crackmix
    python -m scripts.colab_prepare yolo   [--codebrim <folder>]       # crackmix (+CODEBRIM boxes) -> YOLO-seg dataset
    python -m scripts.colab_prepare negatives <sdnet_folder>           # crack-free images for the false-alarm rate

Pairing is by file name: an image and its mask share a name once words like mask/label/gt/lab/img are
removed. Nothing is guessed silently: every step prints how many items it found, and zero is reported.
"""
import argparse
import hashlib
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import config

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
MASK_WORDS = {"mask", "masks", "lab", "label", "labels", "gt", "groundtruth", "ground", "truth", "annotation",
              "annotations", "seg", "segmentation", "annot", "bw"}
IMG_WORDS = {"img", "imgs", "image", "images", "rgb", "photo", "photos"}
CLASSES = ["crack", "spalling", "exposed_bars", "corrosion_stain", "efflorescence"]
CODEBRIM_MAP = {"crack": 0, "spallation": 1, "spalling": 1, "exposedbars": 2, "exposedbar": 2,
                "corrosionstain": 3, "efflorescence": 4}
DATASETS = config.DATA_DIR / "datasets"
MAX_SIDE = 1280  # phone photos are ~4000 px: shrinking them makes training and evaluation far faster


def _junk(p):
    """macOS metadata that ships inside many zips; these are not real images or xml."""
    return "__MACOSX" in p.parts or p.name.startswith("._")


def xml_files(root):
    return sorted(p for p in Path(root).rglob("*.xml") if not _junk(p))


def _content_root(root):
    """Skip wrapper folders (a folder holding only one sub-folder), so that a wrapper name such as
    'Concrete Crack Segmentation Dataset' is never read as a mask indicator."""
    root = Path(root)
    for _ in range(5):
        kids = [k for k in root.iterdir() if not k.name.startswith(".") and k.name != "__MACOSX"]
        dirs = [k for k in kids if k.is_dir()]
        if len(dirs) == 1 and not any(k.suffix.lower() in IMG_EXT for k in kids if k.is_file()):
            root = dirs[0]
        else:
            break
    return root


def _read(path, size, flag=cv2.IMREAD_COLOR):
    """Read an image in the orientation that matches `size` (w, h) of its annotation, when that is known.
    Phone photos carry an EXIF rotation that the annotation may or may not have applied."""
    raw = cv2.imread(str(path), flag | cv2.IMREAD_IGNORE_ORIENTATION)
    if raw is None or size is None or (raw.shape[1], raw.shape[0]) == tuple(size):
        return raw
    turned = cv2.imread(str(path), flag)
    return turned if turned is not None and (turned.shape[1], turned.shape[0]) == tuple(size) else raw


def _intact(path):
    """False for truncated files (the CrackSeg rar has a damaged entry)."""
    try:
        with Image.open(path) as im:
            im.load()
        return True
    except Exception:
        return False


def _shrink(img):
    f = MAX_SIDE / max(img.shape[:2])
    if f >= 1:
        return img
    return cv2.resize(img, (round(img.shape[1] * f), round(img.shape[0] * f)), interpolation=cv2.INTER_AREA)


def _words(text):
    return [w for w in re.split(r"[^a-z0-9]+", text.lower()) if w]


def _strip(text, vocab):
    return "_".join(w for w in _words(text) if w not in vocab)


def _is_mask(path, root):
    rel = path.relative_to(root)
    parts = list(rel.parent.parts) + [rel.stem]
    return any(set(_words(p)) & MASK_WORDS for p in parts)


def _key(path, root):
    rel = path.relative_to(root)
    parts = [_strip(p, MASK_WORDS | IMG_WORDS) for p in rel.parent.parts]
    return "/".join(p for p in parts if p) + "|" + _strip(rel.stem, MASK_WORDS | IMG_WORDS)


def all_images(root):
    return [p for p in Path(root).rglob("*") if p.suffix.lower() in IMG_EXT and p.is_file() and not _junk(p)]


def find_pairs(root):
    """[(image_path, mask_path)] matched by name. Unmatched files are ignored."""
    root = _content_root(root)
    imgs, masks = {}, {}
    for p in all_images(root):
        (masks if _is_mask(p, root) else imgs).setdefault(_key(p, root), []).append(p)
    out = []
    for k, ip in imgs.items():
        if k in masks:
            out.append((sorted(ip)[0], sorted(masks[k])[0]))
    return sorted(out)


def scan(root):
    pairs = find_pairs(root)
    imgs = all_images(root)
    xmls = xml_files(root)
    print(f"{root}: {len(imgs)} image files, {len(pairs)} image+mask pairs, {len(xmls)} xml")
    base = _content_root(root)
    for ip, mp in pairs[:2]:
        print("  pair example:", ip.relative_to(base), "<->", mp.relative_to(base))
    if not pairs and not xmls:
        print("  examples:", [str(p.relative_to(base)) for p in imgs[:4]])
    return {"images": len(imgs), "pairs": len(pairs), "xml": len(xmls)}


def _bin_mask(path, shape):
    m = _read(path, (shape[1], shape[0]), cv2.IMREAD_GRAYSCALE)
    if m is None:
        return None
    b = (m > 127) if m.max() > 1 else (m > 0)
    if b.mean() > 0.5:  # dark crack on a white background: flip it
        b = ~b
    if b.shape != shape[:2]:
        b = cv2.resize(b.astype(np.uint8), (shape[1], shape[0]), interpolation=cv2.INTER_NEAREST) > 0
    return b


def build_crackmix(sources, out=None, test_frac=0.15, seed=0):
    """Pool image+mask pairs from several folders into DeepCrack-style train/test folders."""
    out = Path(out or DATASETS / "crackmix")
    if out.exists():
        shutil.rmtree(out)
    for d in ("train_img", "train_lab", "test_img", "test_lab"):
        (out / d).mkdir(parents=True)
    rng = np.random.default_rng(seed)
    counts = {"train": 0, "test": 0, "skipped_empty": 0, "skipped_unreadable": 0}
    for si, src in enumerate(sources):
        pairs = find_pairs(src)
        print(f"  {Path(src).name}: {len(pairs)} pairs")
        for n, (ip, mp) in enumerate(pairs):
            img = mask = None
            if _intact(ip) and _intact(mp):
                m = cv2.imread(str(mp), cv2.IMREAD_GRAYSCALE | cv2.IMREAD_IGNORE_ORIENTATION)
                img = _read(ip, None if m is None else (m.shape[1], m.shape[0]))
                mask = _bin_mask(mp, img.shape) if img is not None else None
            if img is None or mask is None:
                counts["skipped_unreadable"] += 1
                continue
            if not mask.any():
                counts["skipped_empty"] += 1
                continue
            small = _shrink(img)
            if small.shape != img.shape:  # area resize + low threshold keeps thin cracks connected
                mask = cv2.resize(mask.astype(np.float32), (small.shape[1], small.shape[0]),
                                  interpolation=cv2.INTER_AREA) > 0.25
                img = small
            split = "test" if rng.random() < test_frac else "train"
            name = f"s{si}_{n:05d}"
            cv2.imwrite(str(out / f"{split}_img" / f"{name}.jpg"), img)
            cv2.imwrite(str(out / f"{split}_lab" / f"{name}.png"), mask.astype(np.uint8) * 255)
            counts[split] += 1
    print("crackmix:", counts, "->", out)
    if counts["train"] == 0:
        print("WARNING: no usable image+mask pairs found. Run `scan` on each folder and check the names.")
    return counts


def parse_voc(xml_path):
    """[(class_name, x1, y1, x2, y2)] and (w, h) or None, from a Pascal-VOC style xml."""
    try:
        root = ET.parse(xml_path).getroot()
    except (ET.ParseError, ValueError, LookupError):
        return [], None
    size = root.find("size")
    wh = None
    if size is not None and size.findtext("width") and size.findtext("height"):
        wh = (int(float(size.findtext("width"))), int(float(size.findtext("height"))))
    boxes = []
    for obj in root.iter("object"):
        bb = obj.find("bndbox")
        name = (obj.findtext("name") or "").lower()
        if bb is None:
            continue
        v = [float(bb.findtext(k) or 0) for k in ("xmin", "ymin", "xmax", "ymax")]
        defect = obj.find("Defect")
        if defect is None:
            names = [name]
        else:  # CODEBRIM is multi-label: <Defect><Crack>1</Crack>...</Defect>, <name> is just "defect"
            names = [c.tag.lower() for c in defect if (c.text or "").strip() == "1"]
        boxes += [(re.sub(r"[^a-z]", "", n), *v) for n in names if n != "background"]
    return boxes, wh


def _poly_lines(mask, cls):
    h, w = mask.shape
    m = cv2.dilate(mask.astype(np.uint8), np.ones((3, 3), np.uint8))
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    lines = []
    for c in cnts:
        if cv2.contourArea(c) < 15 and len(c) < 8:
            continue
        c = cv2.approxPolyDP(c, 0.8, True).reshape(-1, 2)
        if len(c) < 3:
            continue
        lines.append(f"{cls} " + " ".join(f"{x / w:.5f} {y / h:.5f}" for x, y in c))
    return lines


def _box_line(cls, x1, y1, x2, y2, w, h):
    x1, x2 = sorted((min(max(x1, 0), w), min(max(x2, 0), w)))
    y1, y2 = sorted((min(max(y1, 0), h), min(max(y2, 0), h)))
    if x2 - x1 < 4 or y2 - y1 < 4:
        return None
    pts = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
    return f"{cls} " + " ".join(f"{x / w:.5f} {y / h:.5f}" for x, y in pts)


def _link(src, dst):
    try:
        os.symlink(os.path.abspath(src), dst)
    except OSError:
        shutil.copy(src, dst)


def build_yolo_seg(crackmix=None, codebrim=None, out=None, val_frac=0.15, seed=0):
    """YOLO segmentation dataset: crack masks (precise polygons) + CODEBRIM defects (boxes as 4-point polygons)."""
    crackmix = Path(crackmix or DATASETS / "crackmix")
    out = Path(out or DATASETS / "damage_seg")
    if out.exists():
        shutil.rmtree(out)
    for s in ("train", "val"):
        (out / "images" / s).mkdir(parents=True)
        (out / "labels" / s).mkdir(parents=True)
    rng = np.random.default_rng(seed)
    n = {"crack_masks": 0, "codebrim_images": 0, "codebrim_objects": 0, "codebrim_unmapped": 0}
    for ip in sorted((crackmix / "train_img").glob("*.jpg")):
        mask = cv2.imread(str(crackmix / "train_lab" / f"{ip.stem}.png"), 0) > 127
        lines = _poly_lines(mask, 0)
        if not lines:
            continue
        s = "val" if rng.random() < val_frac else "train"
        _link(ip, out / "images" / s / ip.name)
        (out / "labels" / s / f"{ip.stem}.txt").write_text("\n".join(lines))
        n["crack_masks"] += 1
    if codebrim:
        codebrim = Path(codebrim)
        by_stem = {}
        for p in all_images(codebrim):
            by_stem.setdefault(p.stem, p)
        for xp in xml_files(codebrim):
            ip = by_stem.get(xp.stem)
            if ip is None:
                continue
            boxes, wh = parse_voc(xp)
            if not boxes:
                continue
            im = _read(ip, wh)
            if im is None:
                continue
            if wh is None:
                wh = (im.shape[1], im.shape[0])
            lines = []
            for name, x1, y1, x2, y2 in boxes:
                cls = CODEBRIM_MAP.get(name)
                if cls is None:
                    n["codebrim_unmapped"] += 1
                    continue
                line = _box_line(cls, x1, y1, x2, y2, *wh)
                if line:
                    lines.append(line)
            if not lines:
                continue
            s = "val" if rng.random() < val_frac else "train"
            cv2.imwrite(str(out / "images" / s / f"cb_{ip.stem}.jpg"), _shrink(im))  # labels are relative
            (out / "labels" / s / f"cb_{ip.stem}.txt").write_text("\n".join(lines))
            n["codebrim_images"] += 1
            n["codebrim_objects"] += len(lines)
    yaml = out.parent / "damage_seg.yaml"
    yaml.write_text(f"path: {out.resolve()}\ntrain: images/train\nval: images/val\nnames:\n" +
                    "".join(f"  {i}: {c}\n" for i, c in enumerate(CLASSES)))
    print("yolo-seg dataset:", n, "->", yaml)
    if codebrim and n["codebrim_images"] == 0:
        print("WARNING: no CODEBRIM annotations were converted. Check the xml format with `scan`.")
    return yaml, n


def build_negatives(sdnet, out=None, limit=300, seed=0):
    """Crack-free photos from SDNET2018 (folders named U*: UW walls, UP pavements, UD decks), walls first."""
    out = Path(out or DATASETS / "negatives")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    imgs = all_images(sdnet)
    walls = [p for p in imgs if p.parent.name.upper() == "UW"]
    others = [p for p in imgs if p.parent.name.upper() in ("UP", "UD")]
    rng = np.random.default_rng(seed)
    pick = list(rng.permutation(walls)[:limit])
    if len(pick) < limit:
        pick += list(rng.permutation(others)[: limit - len(pick)])
    for i, p in enumerate(pick):
        _link(p, out / f"{i:04d}{p.suffix.lower()}")
    print(f"negatives: {len(pick)} crack-free images (walls: {len(walls)}, other: {len(others)}) -> {out}")
    return len(pick)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan").add_argument("folder")
    sub.add_parser("crack").add_argument("folders", nargs="+")
    y = sub.add_parser("yolo")
    y.add_argument("--codebrim")
    sub.add_parser("negatives").add_argument("folder")
    a = ap.parse_args()
    if a.cmd == "scan":
        scan(a.folder)
    elif a.cmd == "crack":
        build_crackmix(a.folders)
    elif a.cmd == "yolo":
        build_yolo_seg(codebrim=a.codebrim)
    else:
        build_negatives(a.folder)
