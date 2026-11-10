"""Reproducible numerical smoke run on artificial strokes, not real handwriting.

Run: python -m deblurring.smoke --output outputs/deblur-smoke
"""

import argparse
import csv
from dataclasses import asdict
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from framework.io import write_image, write_json
from .api import DeblurConfig
from .experiments import benchmark, synthesize


def stroke_phantom() -> np.ndarray:
    image = np.ones((96, 128), np.float32)
    image[20:70, 20:24] = .1
    image[20:24, 20:65] = .1
    image[45:49, 20:60] = .1
    image[20:70, 75:79] = .1
    image[66:70, 75:108] = .1
    return image


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="outputs/deblur-smoke")
    args = parser.parse_args()
    target = Path(args.output).resolve()
    if target.exists() and any(target.iterdir()):
        parser.error("Choose a new/empty output directory")
    target.mkdir(parents=True, exist_ok=True)
    write_image(target / "clean.png", stroke_phantom())
    clean = target / "clean.jsonl"
    clean.write_text(json.dumps({"page_id": "artificial-strokes", "split": "tuning", "clean": "clean.png"}) + "\n", encoding="utf-8")
    pairs = synthesize(str(clean), str(target / "pairs"), sigmas=[1.2], motion_lengths=[],
                       motion_angles=[0], noise_std=0, seed=253)
    config = DeblurConfig(iterations=20, sigma=1.2)
    methods = ["rl", "wiener", "rl_tv", "adaptive_rl"]
    result = benchmark(str(pairs), str(target / "oracle"), config=config, methods=methods,
                       psf_source="oracle", split="tuning")
    benchmark(str(pairs), str(target / "estimated"), config=DeblurConfig(iterations=20), methods=methods,
              psf_source="estimated", split="tuning")
    with result.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    # Scientific diagnostic figure, nearest-neighbor enlargement for visible strokes.
    sheet = Image.new("RGB", (6*256, 240), "#eeeeee")
    draw = ImageDraw.Draw(sheet)
    sample_id = "artificial-strokes-00-gaussian"
    images = [("clean", target/"clean.png"), ("blurred", target/"pairs"/"images"/f"{sample_id}.png")]
    images += [(method, target/"oracle"/sample_id/f"{method}.png") for method in methods]
    for index, (label, path) in enumerate(images):
        with Image.open(path) as source:
            sheet.paste(source.convert("RGB").resize((256, 192), Image.Resampling.NEAREST), (index*256, 24))
        draw.text((index*256+8, 5), label, fill="black")
    sheet.save(target/"comparison.png")
    write_json(target/"summary.json", {"warning": "Artificial stroke phantom; not real handwriting or OCR validation",
                                      "config": asdict(config), "metrics": rows})
    for row in rows:
        print(f"{row['method']:12} PSNR={row['psnr_db']} SSIM={row['ssim']}")
    print(f"Comparison: {target/'comparison.png'}")


if __name__ == "__main__":
    main()
