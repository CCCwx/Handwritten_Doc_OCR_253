import json
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps

from .contracts import validate_image


def read_image(path: str | Path, *, grayscale: bool = False) -> np.ndarray:
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
        # Composite transparent sources on paper white, not black.
        if image.mode in ("RGBA", "LA") or "transparency" in image.info:
            rgba = image.convert("RGBA")
            image = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba)
        image = image.convert("L" if grayscale else "RGB")
        return np.asarray(image, dtype=np.float32) / 255.0


def write_image(path: str | Path, image: np.ndarray) -> None:
    array = validate_image(image)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.rint(array * 255).astype(np.uint8)).save(target)


def write_json(path: str | Path, value: Any) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
