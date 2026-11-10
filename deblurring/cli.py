import argparse
from dataclasses import fields
import json
from pathlib import Path

from framework.io import read_image, write_image, write_json
from .api import DeblurConfig, DeblurModule
from .experiments import benchmark, calibrate_iterations, synthesize
from .models import DocResModel


def _config(args) -> DeblurConfig:
    values = {}
    if args.config:
        values = json.loads(Path(args.config).read_text(encoding="utf-8-sig"))
        allowed = {field.name for field in fields(DeblurConfig)}
        if not isinstance(values, dict) or set(values) - allowed:
            raise ValueError("Config must be an object containing only DeblurConfig fields")
    for name in ("method", "sigma", "iterations", "psf_kind", "motion_length", "motion_angle", "tv_weight"):
        value = getattr(args, name, None)
        if value is not None:
            values[name] = value
    return DeblurConfig(**values)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Independent document deblurring module")
    sub = parser.add_subparsers(dest="command", required=True)

    def options(child):
        child.add_argument("--config", help="JSON DeblurConfig; CLI options override fields")
        child.add_argument("--sigma", type=float)
        child.add_argument("--iterations", type=int)
        child.add_argument("--psf-kind", choices=["gaussian", "motion", "auto"])
        child.add_argument("--motion-length", type=float)
        child.add_argument("--motion-angle", type=float)
        child.add_argument("--tv-weight", type=float)

    run = sub.add_parser("restore", help="Restore a single image and save diagnostics")
    options(run)
    run.add_argument("--method", choices=["rl", "wiener", "adaptive_rl", "rl_tv", "docres"])
    run.add_argument("--input", required=True)
    run.add_argument("--output", required=True, help="PNG output (lossless)")
    run.add_argument("--grayscale", action="store_true")

    model = sub.add_parser('docres', help='Actual local DocRes inference with overlap tiling')
    model.add_argument('--input', required=True)
    model.add_argument('--output', required=True)
    model.add_argument('--repo', default='external/DocRes')
    model.add_argument('--weights', default='weights/docres/docres.pkl')
    model.add_argument('--tile', type=int, default=512)
    model.add_argument('--overlap', type=int, default=64)
    model.add_argument('--grayscale', action='store_true')

    synth = sub.add_parser("synthesize", help="Create paired blur data from a split clean-page manifest")
    synth.add_argument("--manifest", required=True)
    synth.add_argument("--output", required=True)
    synth.add_argument("--sigmas", type=float, nargs="+", default=[0.7, 1.2, 2.0])
    synth.add_argument("--motion-lengths", type=float, nargs="*", default=[5.0, 9.0])
    synth.add_argument("--motion-angles", type=float, nargs="+", default=[0.0, 45.0])
    synth.add_argument("--noise-std", type=float, default=0.003)
    synth.add_argument("--seed", type=int, default=253)

    bench = sub.add_parser("benchmark", help="Aligned-pair PSNR/SSIM; includes no-preprocessing baseline")
    options(bench)
    bench.add_argument("--manifest", required=True)
    bench.add_argument("--output", required=True)
    bench.add_argument("--methods", nargs="+", default=["rl", "wiener", "rl_tv", "adaptive_rl"])
    bench.add_argument("--psf-source", choices=["fixed", "estimated", "oracle"], default="estimated")
    bench.add_argument("--split", choices=["tuning", "test"], default="tuning")

    tune = sub.add_parser("calibrate", help="Fit Gaussian iteration caps from a tuning-only manifest")
    options(tune)
    tune.add_argument("--manifest", required=True)
    tune.add_argument("--output", required=True)
    tune.add_argument("--sigma-bounds", type=float, nargs="+", required=True)
    tune.add_argument("--candidates", type=int, nargs="+", default=[10, 20, 30, 50])
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.command in {"restore", "docres"}:
            source, target = Path(args.input).resolve(), Path(args.output).resolve()
            if target.suffix.lower() != ".png":
                raise ValueError("Use a .png output so JPEG compression does not alter restoration")
            if source == target or target.exists() or target.with_suffix(".json").exists():
                raise FileExistsError("Use a new output path; input and previous results are preserved")
            if args.command == 'docres':
                if args.tile < 64 or args.tile%8 or not 0 <= args.overlap < args.tile/2:
                    raise ValueError('DocRes tile must be a multiple of 8 >=64 and overlap in [0,tile/2)')
                module = DocResModel(args.repo,args.weights,args.tile,args.overlap)
            else:
                module = DeblurModule(_config(args))
            result = module.run(read_image(source, grayscale=args.grayscale))
            write_image(target, result.image)
            write_json(target.with_suffix(".json"), {"module": result.module, "method": result.method,
                       "elapsed_ms": result.elapsed_ms, "input": str(source), "diagnostics": result.diagnostics})
            print(target)
        elif args.command == "synthesize":
            print(synthesize(args.manifest, args.output, sigmas=args.sigmas, motion_lengths=args.motion_lengths,
                             motion_angles=args.motion_angles, noise_std=args.noise_std, seed=args.seed))
        elif args.command == "benchmark":
            print(benchmark(args.manifest, args.output, config=_config(args), methods=args.methods,
                            psf_source=args.psf_source, split=args.split))
        else:
            print(calibrate_iterations(args.manifest, args.output, config=_config(args), sigmas=args.sigma_bounds,
                                       candidates=args.candidates))
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    main()
