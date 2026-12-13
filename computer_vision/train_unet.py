"""U-Net crack segmentation (PyTorch) - run on Google Colab / any GPU.   >>> NOT TESTED in the authoring sandbox (no GPU/torch) <<<

    pip install torch torchvision segmentation-models-pytorch
    python -m scripts.prepare_deepcrack
    python -m computer_vision.train_unet --epochs 40
    python -m scripts.evaluate_models --model unet --weights models/unet_crack.pt
    python -m scripts.evaluate_models --summary

The test split is only used by evaluate_models. The best epoch is chosen on a 15% validation split.
Pretrained ImageNet encoder weights are downloaded by segmentation-models-pytorch (needs internet).
"""
import argparse
import random

import cv2
import numpy as np

import config
from scripts.datasets_util import pairs, read

SIZE = 384


def build(encoder="resnet34", pretrained=True):
    import segmentation_models_pytorch as smp
    return smp.Unet(encoder, encoder_weights="imagenet" if pretrained else None, in_channels=3, classes=1)


def _prep(img):
    x = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), (SIZE, SIZE)).astype(np.float32) / 255.0
    x = (x - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
    return x.transpose(2, 0, 1)


class Data:
    def __init__(self, items, train):
        self.items, self.train = items, train

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        img, mask = read(*self.items[i])
        m = cv2.resize(mask.astype(np.uint8), (SIZE, SIZE), interpolation=cv2.INTER_NEAREST)
        x = img
        if self.train:
            if random.random() < .5: x, m = x[:, ::-1], m[:, ::-1]
            if random.random() < .5: x, m = x[::-1], m[::-1]
            x = np.clip(x.astype(np.float32) * random.uniform(.7, 1.3) + random.uniform(-20, 20), 0, 255).astype(np.uint8)
        return _prep(np.ascontiguousarray(x)), np.ascontiguousarray(m)[None].astype(np.float32)


def load(weights):
    import torch
    net = build(pretrained=False)
    net.load_state_dict(torch.load(weights, map_location="cpu"))
    return net.eval()


def predict_proba(net, img):
    import torch
    h, w = img.shape[:2]
    with torch.no_grad():
        p = torch.sigmoid(net(torch.from_numpy(_prep(img))[None]))[0, 0].numpy()
    return cv2.resize(p, (w, h))


def predict_mask(net, img, threshold=0.5):
    return predict_proba(net, img) >= threshold


def main():
    import torch
    from torch.utils.data import DataLoader
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--root", default=str(config.DATA_DIR / "datasets" / "deepcrack"))
    a = ap.parse_args()
    items = pairs(a.root, "train")
    random.Random(0).shuffle(items)
    cut = int(0.85 * len(items))
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    net = build().to(dev)
    opt = torch.optim.AdamW(net.parameters(), 3e-4, weight_decay=1e-4)
    tl = DataLoader(Data(items[:cut], True), a.batch, shuffle=True, num_workers=2)
    vl = DataLoader(Data(items[cut:], False), a.batch)
    bce = torch.nn.BCEWithLogitsLoss()

    def loss_fn(o, y):
        p = torch.sigmoid(o)
        dice = 1 - (2 * (p * y).sum() + 1) / (p.sum() + y.sum() + 1)
        return bce(o, y) + dice

    best = 0
    for ep in range(a.epochs):
        net.train()
        for x, y in tl:
            x, y = x.to(dev), y.to(dev)
            opt.zero_grad(); loss_fn(net(x), y).backward(); opt.step()
        net.eval(); inter = union = 0
        with torch.no_grad():
            for x, y in vl:
                p = (torch.sigmoid(net(x.to(dev))) > .5).float().cpu()
                inter += (p * y).sum().item(); union += ((p + y) > 0).sum().item()
        iou = inter / max(1, union)
        print(f"epoch {ep + 1}/{a.epochs}  val IoU {iou:.3f}")
        if iou > best:
            best = iou
            config.MODEL_PATH.parent.mkdir(exist_ok=True)
            torch.save(net.state_dict(), config.BASE_DIR / "models" / "unet_crack.pt")
    print("best validation IoU", round(best, 3), "-> models/unet_crack.pt")


if __name__ == "__main__":
    main()
