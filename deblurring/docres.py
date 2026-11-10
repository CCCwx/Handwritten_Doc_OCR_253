"""Optional subprocess adapter to the official DocRes CLI, in its own environment."""

from pathlib import Path
import subprocess
import tempfile

import numpy as np

from framework.io import read_image, write_image


def run_docres(image: np.ndarray, *, repo: str | None, python: str | None,
               weights: str | None, timeout: float) -> tuple[np.ndarray, dict]:
    if not repo or not python or not weights:
        raise ValueError("DocRes requires docres_repo, docres_python and docres_weights; no fallback is performed")
    repository, interpreter, checkpoint = (Path(value).resolve() for value in (repo, python, weights))
    for path in (repository / "inference.py", interpreter, checkpoint):
        if not path.is_file():
            raise FileNotFoundError(path)
    with tempfile.TemporaryDirectory(prefix="deblur-docres-") as directory:
        source = Path(directory) / "input.png"
        output = Path(directory) / "result"
        output.mkdir()
        write_image(source, image)
        command = [str(interpreter), "inference.py", "--model_path", str(checkpoint),
                   "--im_path", str(source), "--out_folder", str(output),
                   "--task", "deblurring", "--save_dtsprompt", "0"]
        try:
            completed = subprocess.run(command, cwd=repository, capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", timeout=timeout, check=False)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"DocRes exceeded timeout of {timeout} seconds") from exc
        if completed.returncode:
            raise RuntimeError(f"DocRes failed ({completed.returncode}):\n{completed.stderr[-4000:]}\n{completed.stdout[-2000:]}")
        expected = output / "input_deblurring.png"
        if not expected.is_file():
            raise RuntimeError(f"DocRes did not produce {expected.name}; check upstream CLI compatibility")
        restored = read_image(expected, grayscale=image.ndim == 2)
    if restored.shape != image.shape:
        raise ValueError(f"DocRes changed shape from {image.shape} to {restored.shape}")
    revision_hash = None
    try:
        revision = subprocess.run(["git", "-C", str(repository), "rev-parse", "HEAD"], capture_output=True,
                                  text=True, check=False, timeout=10)
        if revision.returncode == 0:
            revision_hash = revision.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass  # Missing git metadata must not invalidate an otherwise successful restoration.
    return restored, {"backend": "official_docres_cli", "task": "deblurring", "repo": str(repository),
                      "revision": revision_hash,
                      "weights": str(checkpoint), "weights_bytes": checkpoint.stat().st_size,
                      "transport": "8-bit PNG; subprocess starts model for each call"}
