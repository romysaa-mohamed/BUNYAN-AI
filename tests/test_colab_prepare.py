import cv2
import numpy as np

from scripts import colab_prepare as cp


def _w(path, arr):
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), arr)


def _crack(shape=(120, 160)):
    img = np.full((*shape, 3), 150, np.uint8)
    m = np.zeros(shape, np.uint8)
    cv2.line(m, (20, 10), (60, 100), 255, 3)
    img[m > 0] = 40
    return img, m


def test_pairing_styles(tmp_path):
    img, m = _crack()
    # style A: DeepCrack  train_img/x.jpg + train_lab/x.png
    _w(tmp_path / "a" / "train_img" / "001.jpg", img); _w(tmp_path / "a" / "train_lab" / "001.png", m)
    # style B: images/ + masks/ with _mask suffix
    _w(tmp_path / "b" / "images" / "p1.jpg", img); _w(tmp_path / "b" / "masks" / "p1_mask.png", m)
    # style C: same folder, same stem, .jpg image and .png mask under "train"/"test"
    _w(tmp_path / "c" / "train" / "z9.jpg", img); _w(tmp_path / "c" / "train" / "z9_gt.png", m)
    # unpaired image is ignored; same name in different split folder must not cross-match
    _w(tmp_path / "c" / "test" / "z9.jpg", img)
    for sub in "abc":
        assert len(cp.find_pairs(tmp_path / sub)) == 1, sub


def test_build_crackmix_and_yolo_seg(tmp_path, monkeypatch):
    monkeypatch.setattr(cp, "DATASETS", tmp_path / "ds")
    for i in range(12):
        img, m = _crack()
        _w(tmp_path / "src" / "images" / f"{i}.jpg", img)
        _w(tmp_path / "src" / "masks" / f"{i}.png", (m > 0).astype(np.uint8))  # 0/1 masks
    empty = np.zeros((120, 160), np.uint8)
    _w(tmp_path / "src" / "images" / "empty.jpg", _crack()[0]); _w(tmp_path / "src" / "masks" / "empty.png", empty)
    c = cp.build_crackmix([tmp_path / "src"])
    assert c["train"] + c["test"] == 12 and c["skipped_empty"] == 1
    # CODEBRIM-like VOC xml
    cb = tmp_path / "cb"
    _w(cb / "images" / "image_1.jpg", _crack()[0])
    (cb / "annotations").mkdir()
    (cb / "annotations" / "image_1.xml").write_text(
        "<annotation><size><width>160</width><height>120</height></size>"
        "<object><name>Spallation</name><bndbox><xmin>10</xmin><ymin>10</ymin><xmax>80</xmax><ymax>60</ymax></bndbox></object>"
        "<object><name>Crack</name><bndbox><xmin>1</xmin><ymin>1</ymin><xmax>3</xmax><ymax>3</ymax></bndbox></object>"
        "<object><name>Weird</name><bndbox><xmin>10</xmin><ymin>10</ymin><xmax>80</xmax><ymax>60</ymax></bndbox></object>"
        "</annotation>")
    yaml, n = cp.build_yolo_seg(codebrim=cb)
    assert n["crack_masks"] > 0 and n["codebrim_images"] == 1 and n["codebrim_objects"] == 1
    assert n["codebrim_unmapped"] == 1
    assert "0: crack" in yaml.read_text() and "1: spalling" in yaml.read_text()
    label = next((tmp_path / "ds" / "damage_seg" / "labels").rglob("cb_*.txt")).read_text().split()
    assert label[0] == "1" and len(label) == 9 and all(0 <= float(v) <= 1 for v in label[1:])


def test_negatives(tmp_path, monkeypatch):
    monkeypatch.setattr(cp, "DATASETS", tmp_path / "ds")
    for i in range(5):
        _w(tmp_path / "sd" / "W" / "UW" / f"{i}.jpg", _crack()[0])
        _w(tmp_path / "sd" / "W" / "CW" / f"c{i}.jpg", _crack()[0])
    assert cp.build_negatives(tmp_path / "sd", limit=3) == 3
