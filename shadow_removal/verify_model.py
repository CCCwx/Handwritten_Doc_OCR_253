"""Compare real local weights/prompt/padding against extracted upstream functions."""

import ast
from pathlib import Path
import tempfile

import numpy as np

from framework.io import read_image, write_image, write_json
from .docres import DocResShadow, background_prompt


def definitions(path, names):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    if {n.name for n in nodes} != names:
        raise ValueError("Upstream functions changed")
    return compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec")


def verify(output="outputs/shadow-model-verification"):
    import cv2
    from .study import new_directory
    target = new_directory(output)
    model = DocResShadow(max_side=1024)
    source = model.repo / "input/for_deshadowing.jpg"
    image = read_image(source)
    # Bound validation cost while checking non-stride dimensions and RGB conversion.
    patch = image[:257, :389]
    if patch.shape[:2] != (257, 389):
        patch = cv2.resize(image, (389, 257))
    bgr = np.rint(patch[..., ::-1] * 255).astype(np.uint8)
    namespace = {"np": np, "cv2": cv2, "torch": model.torch, "DEVICE": model.torch.device(model.device)}
    exec(definitions(model.repo / "data/preprocess/crop_merge_image.py", {"stride_integral"}), namespace)
    exec(definitions(model.repo / "inference.py", {"deshadow_prompt", "deshadowing"}), namespace)
    prompt_error = int(np.max(np.abs(background_prompt(bgr).astype(int) - namespace["deshadow_prompt"](bgr).astype(int))))
    with tempfile.TemporaryDirectory(dir=target) as folder:
        filename = Path(folder) / "patch.png"
        write_image(filename, patch)
        *_, original = namespace["deshadowing"](model.model, str(filename))
        tree = ast.parse((model.repo / "inference.py").read_text(encoding="utf-8"))
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "deshadowing")
        code = ast.unparse(node).replace("def deshadowing(", "def deshadowing_fp32(")
        code = code.replace(".cpu().numpy()", ".float().cpu().numpy()")
        exec(compile(code, "upstream_fp32_writeback", "exec"), namespace)
        *_, fp32 = namespace["deshadowing_fp32"](model.model, str(filename))
    native_result = model.run(patch)
    native = np.rint(native_result.image[..., ::-1] * 255).astype(np.uint8)
    errors = {"prompt_max_byte_error": prompt_error,
              "original_max_byte_error": int(np.max(np.abs(native.astype(int) - original.astype(int)))),
              "same_writeback_max_byte_error": int(np.max(np.abs(native.astype(int) - fp32.astype(int))))}
    write_image(target / "official_patch_input.png", patch)
    write_image(target / "official_patch_restored.png", native_result.image)
    # Exercise the aspect-preserving, illumination-reconstruction branch too.
    model.max_side = 256
    adapted = model.run(image)
    write_image(target / "official_example_memory_adapted.png", adapted.image)
    write_json(target / "verification.json", {**errors, "model": model.metadata,
               "adapted_input_shape": list(image.shape), "adapted_output_shape": list(adapted.image.shape),
               "scope": "Small direct path equals upstream with FP32 writeback; reduced-resolution path only sanity-checked, no GT metrics"})
    if prompt_error or errors["original_max_byte_error"] > 1 or errors["same_writeback_max_byte_error"]:
        raise AssertionError(errors)
    print(errors)


if __name__ == "__main__":
    verify()
