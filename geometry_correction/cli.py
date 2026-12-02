"""Geometry CLI: explicit inputs and new outputs; never fetch models or data."""

import argparse
from dataclasses import fields, replace
import json
from pathlib import Path

from framework.io import read_image, write_image, write_json
from .api import GeometryConfig, GeometryModule


def load_config(path=None):
    value = json.loads(Path(path).read_text(encoding="utf-8-sig")) if path else {}
    if not isinstance(value, dict) or set(value) - {field.name for field in fields(GeometryConfig)}:
        raise ValueError("Config must contain only GeometryConfig fields")
    return GeometryConfig(**value)


def parser():
    cli = argparse.ArgumentParser(description="Planar document geometry; no weight downloads")
    commands = cli.add_subparsers(dest="command", required=True)
    for name in ("restore", "benchmark"):
        run = commands.add_parser(name)
        run.add_argument("--output", required=True)
        run.add_argument("--config")
        run.add_argument("--aspect-ratio", type=float, help="Known page width / height; omit for approximate opposite-edge ratio")
        run.add_argument("--long-side", type=int)
        if name == "restore":
            run.add_argument("--input", required=True)
            run.add_argument("--method", choices=["none", "contour", "confidence_guided"])
            run.add_argument("--artifacts", action="store_true")
        else:
            run.add_argument("--manifest", required=True)
            run.add_argument("--split", choices=["tuning", "test"], default="tuning")
            run.add_argument("--methods", nargs="+", choices=["none", "contour", "confidence_guided", "no_fallback"],
                             default=["none", "contour", "confidence_guided", "no_fallback"])
            run.add_argument("--ocr-path", help="Existing local TrOCR directory; model loading is local-only")
    smoke = commands.add_parser("smoke", help="Artificial geometric fixtures, not handwriting or OCR evidence")
    smoke.add_argument("--output", required=True)
    synth = commands.add_parser("synthesize", help="Project clean page images using fixed known homographies")
    synth.add_argument("--manifest", required=True)
    synth.add_argument("--output", required=True)
    synth.add_argument("--long-side", type=int, default=600)
    return cli


def main():
    cli = parser()
    args = cli.parse_args()
    try:
        if args.command in {"restore", "benchmark"}:
            config = load_config(args.config)
            overrides = {}
            for argument, field in (("aspect_ratio", "aspect_ratio"), ("long_side", "output_long_side"), ("method", "method")):
                value = getattr(args, argument, None)
                if value is not None:
                    overrides[field] = value
            config = replace(config, **overrides)
        if args.command == "restore":
            source, target = Path(args.input).resolve(), Path(args.output).resolve()
            artifacts_dir = target.with_name(target.stem + "_artifacts")
            if target.suffix.lower() != ".png":
                raise ValueError("Use a lossless .png output")
            if source == target or target.exists() or target.with_suffix(".json").exists() or artifacts_dir.exists():
                raise FileExistsError("Use a new output path; source and existing results are preserved")
            result, artifacts = GeometryModule(config).run_with_artifacts(read_image(source))
            write_image(target, result.image)
            if args.artifacts:
                artifacts_dir.mkdir(parents=True)
                for name, array in artifacts.items():
                    write_image(artifacts_dir / f"{name}.png", array)
            write_json(target.with_suffix(".json"), {"module": result.module, "method": result.method,
                       "input": str(source), "elapsed_ms": result.elapsed_ms, "diagnostics": result.diagnostics})
            print(f"{target} ({result.diagnostics['status']})")
        else:
            from . import study
            if args.command == "smoke":
                print(study.smoke(args.output))
            elif args.command == "synthesize":
                print(study.synthesize(args.manifest, args.output, args.long_side))
            else:
                print(study.benchmark(args.manifest, args.output, config, args.methods, args.split, args.ocr_path))
    except ImportError as exc:
        cli.exit(2, f"error: Missing optional OCR dependency ({exc}); no download was attempted\n")
    except (OSError, ValueError, TypeError, RuntimeError) as exc:
        cli.exit(2, f"error: {exc}\n")
