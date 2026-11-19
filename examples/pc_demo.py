#!/usr/bin/env python3
"""Render one Bayer frame through Normal and Lowlight ISP on the host."""

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "isppipeline" / "sw"))
from checker import dark_ratio, selected_mode
from default_isp_pipeline import run_default_isp
from lowlight_isp_pipeline import run_lowlight_isp


def sample_rgb():
    y, x = np.indices((192, 256))
    scene = np.full((192, 256, 3), (24, 20, 30), dtype=np.uint8)
    scene[(x - 75) ** 2 + (y - 75) ** 2 < 36 ** 2] = (224, 132, 55)
    scene[105:160, 125:230] = (84, 160, 220)
    return scene


def rgb_to_bayer(rgb):
    # Convert sRGB to approximate linear RGGB samples, left-aligned for the ISP reference.
    srgb = rgb.astype(np.float32) / 255
    linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
    raw = np.empty(rgb.shape[:2], dtype=np.uint16)
    for y, x, channel in ((0, 0, 0), (0, 1, 1), (1, 0, 1), (1, 1, 2)):
        raw[y::2, x::2] = np.rint(linear[y::2, x::2, channel] * 4095).astype(np.uint16)
    return raw << 4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--image", type=Path, help="Optional RGB image to approximate a Bayer input")
    parser.add_argument("--yolo-weights", type=Path, help="Optional local YOLOv8n .pt file")
    args = parser.parse_args()
    if args.yolo_weights is not None and not args.yolo_weights.is_file():
        parser.error(f"YOLO weights not found: {args.yolo_weights}")
    if args.image is None:
        rgb = sample_rgb()
    else:
        with Image.open(args.image) as image:
            rgb = np.asarray(image.convert("RGB"))
    height, width = rgb.shape[:2]
    if min(height, width) < 2:
        parser.error("the input must be at least 2×2 pixels")
    raw = rgb_to_bayer(rgb)
    mode = selected_mode(raw, width, height)
    args.out.mkdir(parents=True, exist_ok=True)
    print(f"INPUT {width}x{height} approximate RGGB")
    print(f"CHECKER {mode} dark_ratio={dark_ratio(raw):.3f}")
    for arm, render in (("normal", run_default_isp), ("lowlight", run_lowlight_isp)):
        Image.fromarray(render(raw, width, height)).save(args.out / f"{arm}.png")
    if args.yolo_weights is not None:
        try:
            from ultralytics import YOLO
        except ImportError:
            parser.error("install Ultralytics for --yolo-weights")
        model = YOLO(str(args.yolo_weights))
        result = model.predict(str(args.out / f"{mode}.png"), device="cpu", verbose=False)[0]
        result.save(filename=str(args.out / "detections.jpg"))
        print(f"YOLO detections={len(result.boxes)}")
    print(f"PASS {args.out.resolve()}")


if __name__ == "__main__":
    main()
