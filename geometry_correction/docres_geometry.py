"""Pinned DocRes dewarping: cached CPU models and an explicit backward field."""

from collections.abc import Mapping
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import threading
import time

import numpy as np

from framework.contracts import RestorationResult, validate_image

SOURCE_REVISION = 'd3e3a18c7c7ad10e4615ca2eb6a10f83128d8560'
CHECKPOINTS = {
    'docres': (183260711, '1d6a89d754fe1e58ffd1865eab0ef3f03344798d39197b2d9a77ce4fbc8c02fd'),
    'mbd': (712981585, '7c2dc15a6b0e613adf7c3a794891f44caef544b92c5898ac610ae689e9cd9085'),
}
_IMPORT_LOCK = threading.RLock()


def _sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load_architectures(repo):
    """Import definitions only; restore all temporary generic module/path entries."""
    repo = Path(repo).resolve()
    def load(path, name):
        spec = importlib.util.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:
            raise ImportError(f'Cannot import pinned architecture: {path}')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    suffix = hashlib.sha256(str(repo).encode()).hexdigest()[:12]
    restormer = load(repo / 'models/restormer_arch.py', f'_geometry_docres_restormer_{suffix}')
    # The pinned DeepLab sources use absolute model.* imports. They are needed
    # only during import; retained class globals bind their imported definitions.
    with _IMPORT_LOCK:
        saved_path = sys.path[:]
        saved_modules = {k: v for k, v in sys.modules.items() if k == 'model' or k.startswith('model.')}
        try:
            for key in saved_modules:
                del sys.modules[key]
            sys.path.insert(0, str(repo / 'data/MBD'))
            deeplab = load(repo / 'data/MBD/model/deep_lab_model/deeplab.py', f'_geometry_docres_deeplab_{suffix}')
        finally:
            for key in list(sys.modules):
                if key == 'model' or key.startswith('model.'):
                    del sys.modules[key]
            sys.modules.update(saved_modules)
            sys.path[:] = saved_path
    return restormer.Restormer, deeplab.DeepLab


def _bgr_image(image):
    image = np.asarray(image)
    if image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] != 3 or min(image.shape[:2]) < 3:
        raise ValueError('Expected uint8 BGR HxWx3 with height/width >= 3')
    return image


def _output(values, shape, name):
    import torch
    if not isinstance(values, torch.Tensor) or tuple(values.shape) != shape or not values.is_floating_point():
        raise ValueError(f'{name} must return floating tensor {shape}')
    if not torch.isfinite(values).all().item():
        raise ValueError(f'{name} returned nonfinite values')
    return values


def infer_mask(bgr_uint8, model, *, return_debug=False):
    """Exact pinned MBD preprocessing/postprocessing; supplied model is already cached."""
    import cv2
    import torch
    import torch.nn.functional as F
    bgr = _bgr_image(bgr_uint8)
    h, w = bgr.shape[:2]
    rgb = cv2.cvtColor(cv2.GaussianBlur(cv2.resize(bgr, (448, 448)), (15, 15), 0, 0), cv2.COLOR_BGR2RGB)
    tensor = torch.from_numpy((rgb.astype(float) / 255.).transpose(2, 0, 1)[None]).float()
    with torch.inference_mode():
        prediction = _output(model(tensor), (1, 1, 448, 448), 'MBD')
        if prediction.min().item() < 0 or prediction.max().item() > 1:
            raise ValueError('MBD sigmoid probabilities must lie in [0,1]')
        # Do not add align_corners or change the upstream default nearest mode.
        mask = F.interpolate(prediction[:, 0].unsqueeze(1), (h, w))[0, 0].cpu().numpy()
        mask = (mask * 255).astype(np.uint8)
    kernel = np.ones((3, 3))
    mask = cv2.erode(cv2.dilate(mask, kernel, iterations=3), kernel, iterations=3)
    mask[mask > 100] = 255
    mask[mask < 100] = 0  # Exactly100 intentionally retains the source behavior.
    if return_debug:
        return mask, prediction[0, 0].cpu().numpy().astype(np.float32, copy=True)
    return mask


def predict_grid(bgr_uint8, mask_uint8, model, *, return_debug=False):
    """Return official output->input pixel field and normalized256 prompt (no H)."""
    import cv2
    import torch
    bgr = _bgr_image(bgr_uint8)
    mask = np.asarray(mask_uint8)
    h, w = bgr.shape[:2]
    if mask.dtype != np.uint8 or mask.shape != (h, w):
        raise ValueError('Mask must be uint8 with the source image height/width')
    yy, xx = np.indices((256, 256), dtype=np.float32)
    base = np.stack((xx, yy), axis=-1) / 256
    # Preserve the upstream float64 mask division before the tensor.float cast.
    prompt = np.concatenate((base, (cv2.resize(mask, (256, 256)) / 255)[..., None]), axis=-1)
    masked = bgr.copy()
    masked[mask == 0] = 0
    small = cv2.resize(masked, (256, 256)) / 255.
    image_tensor = torch.from_numpy(small.transpose(2, 0, 1)[None]).float()
    prompt_tensor = torch.from_numpy(prompt.transpose(2, 0, 1)[None]).float()
    with torch.inference_mode():
        prediction = _output(model(torch.cat((image_tensor, prompt_tensor), dim=1)), (1, 3, 256, 256), 'DocRes')
        residual = prediction[0].cpu().numpy()
        grid = residual[:2].transpose(1, 2, 0) + base
    for _ in range(15):
        grid = cv2.blur(grid, (3, 3), borderType=cv2.BORDER_REPLICATE)
    # The tuple multiplication's float64 temporary and final FP32 cast are official.
    grid = (cv2.resize(grid, (w, h)) * (w, h)).astype(np.float32)
    if not np.isfinite(grid).all():
        raise ValueError('DocRes produced a nonfinite backward grid')
    if return_debug:
        return grid, prompt, residual.astype(np.float32, copy=True)
    return grid, prompt


def analyze_grid(grid, source_shape):
    """Report bounds/folds without repairing finite mappings or discarding them."""
    grid = np.asarray(grid)
    if (grid.ndim != 3 or grid.shape[2] != 2 or min(grid.shape[:2]) < 2
            or not np.issubdtype(grid.dtype, np.floating) or not np.isfinite(grid).all()):
        raise ValueError('Backward grid must be finite HxWx2 with H/W >= 2')
    size = np.asarray(source_shape[:2], dtype=float)
    if size.shape != (2,) or not np.isfinite(size).all() or np.any(size < 2) or np.any(size != np.rint(size)):
        raise ValueError('Source height/width must be integers >= 2')
    h, w = size
    x, y = grid[..., 0].astype(np.float64), grid[..., 1].astype(np.float64)
    support = ((x >= 0) & (x <= w - 1) & (y >= 0) & (y <= h - 1)).astype(np.float32)
    dx_dy, dx_dx = np.gradient(x)
    dy_dy, dy_dx = np.gradient(y)
    determinant = dx_dx * dy_dy - dx_dy * dy_dx
    info = {'grid_min_xy': grid.min(axis=(0, 1)).astype(float).tolist(),
            'grid_max_xy': grid.max(axis=(0, 1)).astype(float).tolist(),
            'grid_finite_fraction': 1., 'source_support_fraction': float(support.mean()),
            'jacobian_min': float(determinant.min()), 'jacobian_max': float(determinant.max()),
            'jacobian_negative_fraction': float(np.mean(determinant < 0)),
            'jacobian_nonpositive_fraction': float(np.mean(determinant <= 0)),
            'jacobian_near_zero_fraction': float(np.mean(abs(determinant) <= 1e-6)),
            'jacobian_near_zero_threshold': 1e-6,
            'support_semantics': 'Strict source pixel-center bounds; not linear-kernel support',
            'fold_policy': 'Preserve all finite mappings; flag Jacobian statistics only'}
    return support, info


def _load_state(model, path, torch):
    checkpoint = torch.load(path, map_location='cpu', weights_only=True)
    if not isinstance(checkpoint, Mapping) or not isinstance(checkpoint.get('model_state'), Mapping):
        raise ValueError(f'Checkpoint requires a model_state mapping: {path}')
    state = {}
    for key, value in checkpoint['model_state'].items():
        if not isinstance(key, str):
            raise ValueError('Checkpoint state keys must be strings')
        stripped = key.removeprefix('module.')
        if stripped in state:
            raise ValueError('Checkpoint prefix removal creates duplicate keys')
        state[stripped] = value
    model.load_state_dict(state, strict=True)
    # Outer optimizer/epoch state and deserialized duplicate tensors die on return.


class DocResGeometry:
    def __init__(self, repo='external/DocRes', weights='weights/docres/docres.pkl',
                 mbd_weights='weights/mbd/mbd.pkl', device='cpu'):
        import torch
        started = time.perf_counter()
        if str(device) != 'cpu':
            raise ValueError('This validated DocRes geometry adapter supports CPU FP32 only')
        self.repo = Path(repo).resolve()
        record = self.repo.parent / (self.repo.name.lower() + '-source.json')
        source = json.loads(record.read_text())
        if source.get('revision') != SOURCE_REVISION or Path(source.get('snapshot_directory', '')).name != self.repo.name:
            raise ValueError('DocRes source provenance must identify the fixed upstream revision')
        source_hashes = {str(p.relative_to(self.repo)): _sha256(p) for p in sorted(self.repo.rglob('*.py'))}
        if not source_hashes:
            raise ValueError('Pinned DocRes source files are missing')
        assets = {}
        for name, path in [('docres', Path(weights).resolve()), ('mbd', Path(mbd_weights).resolve())]:
            expected_bytes, expected_hash = CHECKPOINTS[name]
            if path.stat().st_size != expected_bytes or _sha256(path) != expected_hash:
                raise ValueError(f'{name} checkpoint does not match the fixed complete payload')
            assets[name] = {'path': str(path), 'bytes': expected_bytes, 'sha256': expected_hash}
        Restormer, DeepLab = load_architectures(self.repo)
        self.mbd_model = DeepLab(num_classes=1, backbone='resnet', output_stride=16, sync_bn=None, freeze_bn=False)
        _load_state(self.mbd_model, assets['mbd']['path'], torch)
        self.mbd_model = self.mbd_model.to(device='cpu', dtype=torch.float32).eval()
        self.model = Restormer(inp_channels=6, out_channels=3, dim=48, num_blocks=[2, 3, 3, 4],
                               num_refinement_blocks=4, heads=[1, 2, 4, 8], ffn_expansion_factor=2.66,
                               bias=False, LayerNorm_type='WithBias', dual_pixel_task=True)
        _load_state(self.model, assets['docres']['path'], torch)
        self.model = self.model.to(device='cpu', dtype=torch.float32).eval()
        self.metadata = {'upstream_revision': SOURCE_REVISION, 'source_sha256': source_hashes,
                         'weights': assets, 'device': 'cpu', 'dtype': 'float32', 'torch': torch.__version__,
                         'num_threads': torch.get_num_threads(), 'mbd_size': [448, 448], 'docres_size': [256, 256],
                         'checkpoint_load': 'weights_only=True; CPU map_location; model_state strict; remove actual module. prefixes only',
                         'model_cache': 'Both models loaded once per adapter; no per-image checkpoint loading',
                         'initialization_elapsed_ms': (time.perf_counter() - started) * 1000,
                         'source_note': 'Pinned source and fixed community-mirror checkpoints; official OneDrive bytes not independently compared',
                         'runtime_parity': 'CPU FP32 port; no CUDA-device numerical parity claim'}

    def run_with_artifacts(self, image):
        import cv2
        image = validate_image(image)
        start = time.perf_counter()
        encoded = np.rint(image * 255).astype(np.uint8)
        bgr = np.repeat(encoded[..., None], 3, axis=-1) if image.ndim == 2 else encoded[..., ::-1].copy()
        mask, probability = infer_mask(bgr, self.mbd_model, return_debug=True)
        after_mask = time.perf_counter()
        grid, prompt, residual = predict_grid(bgr, mask, self.model, return_debug=True)
        after_grid = time.perf_counter()
        restored = cv2.remap(bgr, grid[..., 0], grid[..., 1], cv2.INTER_LINEAR)
        restored = cv2.cvtColor(restored, cv2.COLOR_BGR2GRAY) if image.ndim == 2 else restored[..., ::-1].copy()
        after_remap = time.perf_counter()
        support, grid_info = analyze_grid(grid, bgr.shape)
        warnings = []
        if grid_info['source_support_fraction'] < 1:
            warnings.append('Backward field includes out-of-source pixels; official black border retained')
        if grid_info['jacobian_nonpositive_fraction'] > 0:
            warnings.append('Backward field has nonpositive Jacobian regions; finite field preserved without repair')
        info = dict(self.metadata, **grid_info, status='dewarped', mapping_kind='backward_dense',
                    input_shape=list(image.shape), output_shape=list(restored.shape), grid_shape=list(grid.shape),
                    coordinate_convention='G[y_out,x_out]=(x_input,y_input) in source pixel centers; official /256 and *(W,H)',
                    interpolation='Official cv2.INTER_LINEAR remap of unmasked original BGR; default black constant border',
                    input_transport='EXIF-oriented project RGB/grayscale float -> rounded uint8 BGR; output RGB/grayscale float32',
                    stage_ms={'mask': (after_mask-start)*1000, 'grid': (after_grid-after_mask)*1000,
                              'remap': (after_remap-after_grid)*1000}, warnings=warnings)
        artifacts = {'backward_grid': grid, 'source_support': support,
                     'document_mask': mask.astype(np.float32) / 255, 'document_mask_uint8': mask,
                     'prompt_x': prompt[..., 0].astype(np.float32), 'prompt_y': prompt[..., 1].astype(np.float32),
                     'prompt_mask': prompt[..., 2].astype(np.float32), 'prompt_256': prompt,
                     'mask_probability_448': probability, 'coordinate_residual_256': residual}
        result = RestorationResult(restored.astype(np.float32) / 255, 'geometry_correction', 'docres_dewarping',
                                   (time.perf_counter()-start)*1000, info)
        return result, artifacts

    def run(self, image):
        return self.run_with_artifacts(image)[0]
