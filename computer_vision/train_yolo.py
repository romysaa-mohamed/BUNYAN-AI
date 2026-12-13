"""Train a damage detector, then use it in the app automatically.

    pip install ultralytics
    python -m computer_vision.train_yolo --data data/datasets/damage.yaml

The dataset must be in YOLO format with classes such as: crack, spalling, surface.
The best weights are copied to models/damage.pt.
"""
import argparse
import shutil

import config


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True)
    p.add_argument("--base", default="yolo11n.pt")
    p.add_argument("--epochs", type=int, default=80)
    p.add_argument("--imgsz", type=int, default=640)
    args = p.parse_args()
    from ultralytics import YOLO
    model = YOLO(args.base)
    model.train(data=args.data, epochs=args.epochs, imgsz=args.imgsz)
    shutil.copy(model.trainer.best, config.MODEL_PATH)
    print(f"Saved {config.MODEL_PATH}")


if __name__ == "__main__":
    main()
