"""Local DocRes deshadowing with the upstream global background prompt.

The default 1024 maximum side is a documented memory adaptation: larger pages
are inferred at reduced size and their estimated illumination is upsampled.
No per-tile prompts or deblurring prompt are used.
"""

import hashlib
import importlib.util
from pathlib import Path
import subprocess
import time

import numpy as np

from framework.contracts import RestorationResult, validate_image


def background_prompt(bgr):
    import cv2
    h, w = bgr.shape[:2]
    small = cv2.resize(bgr, (1024, 1024))
    planes = [cv2.medianBlur(cv2.dilate(small[..., i], np.ones((7, 7), np.uint8)), 21)
              for i in range(3)]
    return cv2.resize(cv2.merge(planes), (w, h))


class DocResShadow:
    def __init__(self, repo="external/DocRes", weights="weights/docres/docres.pkl", max_side=1024):
        import torch
        if not isinstance(max_side, int) or max_side < 64 or max_side % 8:
            raise ValueError("max_side must be an integer multiple of 8 >= 64")
        self.repo = Path(repo).resolve()
        weights = Path(weights).resolve()
        architecture_path = self.repo / "models/restormer_arch.py"
        if not architecture_path.is_file() or not weights.is_file():
            raise FileNotFoundError("DocRes source/weights missing; see shadow_removal/README.md")
        spec = importlib.util.spec_from_file_location("_shadow_docres_arch", architecture_path)
        architecture = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(architecture)
        self.torch = torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.dtype = torch.float16 if self.device == "cuda" else torch.float32
        self.model = architecture.Restormer(inp_channels=6, out_channels=3, dim=48, num_blocks=[2, 3, 3, 4],
                                           num_refinement_blocks=4, heads=[1, 2, 4, 8], ffn_expansion_factor=2.66,
                                           bias=False, LayerNorm_type="WithBias", dual_pixel_task=True)
        state = torch.load(weights, map_location="cpu", weights_only=True)["model_state"]
        self.model.load_state_dict({k.removeprefix("module."): v for k, v in state.items()}, strict=True)
        self.model = self.model.to(device=self.device, dtype=self.dtype).eval()
        revision = subprocess.run(["git", "-C", str(self.repo), "rev-parse", "HEAD"],
                                  capture_output=True, text=True, check=True).stdout.strip()
        with weights.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        self.max_side = max_side
        self.metadata = {"architecture_revision": revision, "weights_sha256": digest, "device": self.device,
                         "dtype": str(self.dtype), "max_side": max_side, "task": "deshadowing",
                         "prompt": "upstream 1024x1024 channel dilation 7 and median 21; whole image",
                         "source_note": "Existing community mirror; official OneDrive bytes not independently verified",
                         "memory_policy": "aspect-preserving downscale and illumination reconstruction; no tiling"}

    def _predict(self, combined):
        torch = self.torch
        tensor = torch.from_numpy(combined.transpose(2, 0, 1).copy()).unsqueeze(0).to(self.device, self.dtype)
        with torch.inference_mode():
            pred = self.model(tensor).clamp(0, 1)[0].permute(1, 2, 0).float().cpu().numpy()
        return (pred * 255).astype(np.uint8)

    def run(self, image):
        import cv2
        image = validate_image(image)
        start = time.perf_counter()
        encoded = np.rint(image * 255).astype(np.uint8)
        bgr = np.repeat(encoded[..., None], 3, axis=-1) if image.ndim == 2 else encoded[..., ::-1].copy()
        h, w = bgr.shape[:2]
        prompt = background_prompt(bgr)
        full = np.concatenate([bgr, prompt], axis=-1)
        scale = min(1.0, self.max_side / max(h, w))
        if scale < 1:
            size = (max(8, round(w * scale)), max(8, round(h * scale)))
            reduced = cv2.resize(full, size)
        else:
            reduced = full
        ih, iw = reduced.shape[:2]
        py, px = (-ih) % 8, (-iw) % 8
        padded = cv2.copyMakeBorder(reduced, py, 0, px, 0, cv2.BORDER_REPLICATE)
        pred = self._predict(padded.astype(np.float32) / 255)[py:, px:]
        if scale < 1:
            # Work in byte scale, matching upstream's illumination reconstruction.
            source_small = cv2.resize(bgr, (iw, ih)).astype(np.float32)
            illumination = source_small / np.maximum(pred, 1).astype(np.float32)
            illumination = cv2.resize(illumination, (w, h))
            result = np.clip(bgr.astype(np.float32) / np.maximum(illumination, 1e-5), 0, 255).astype(np.uint8)
        else:
            result = pred
        if image.ndim == 2:
            result = cv2.cvtColor(result, cv2.COLOR_BGR2GRAY)
        else:
            result = result[..., ::-1].copy()
        if self.device == "cuda":
            self.torch.cuda.synchronize()
        info = dict(self.metadata, max_side=self.max_side, input_shape=list(image.shape), inference_shape=list(padded.shape[:2]),
                    downscale_factor=scale, output_writeback="FP32 to uint8; upstream FP16 may differ by 1 level")
        return RestorationResult(result.astype(np.float32) / 255, "shadow_removal", "docres_deshadow",
                                 (time.perf_counter() - start) * 1000, info)
