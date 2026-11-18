import argparse
from dataclasses import fields
import json
from pathlib import Path

import numpy as np

from framework.io import read_image, write_image, write_json
from .api import ShadowConfig, ShadowModule


def load_config(path):
    value = json.loads(Path(path).read_text(encoding="utf-8-sig")) if path else {}
    if not isinstance(value, dict) or set(value) - {f.name for f in fields(ShadowConfig)}:
        raise ValueError("Config must contain only ShadowConfig fields")
    return ShadowConfig(**value)


def parser():
    cli = argparse.ArgumentParser(description="Independent document shadow removal")
    commands = cli.add_subparsers(dest="command", required=True)
    for name in ("restore", "docres"):
        run = commands.add_parser(name)
        run.add_argument("--input", required=True)
        run.add_argument("--output", required=True)
        run.add_argument("--grayscale", action="store_true")
        if name == "restore":
            run.add_argument("--config")
            run.add_argument("--artifacts", action="store_true")
        else:
            run.add_argument("--repo", default="external/DocRes")
            run.add_argument("--weights", default="weights/docres/docres.pkl")
            run.add_argument("--max-side", type=int, default=1024)
    init = commands.add_parser("init-capture")
    init.add_argument("--root", default="data/shadow_capture_pilot")
    init.add_argument("--pages", type=int, choices=[3, 5], default=5)
    init.add_argument("--no-reuse", action="store_true")
    check = commands.add_parser("inspect")
    check.add_argument("--root", default="data/shadow_capture_pilot")
    check.add_argument("--output")
    prep = commands.add_parser("prepare")
    prep.add_argument("--root", default="data/shadow_capture_pilot")
    prep.add_argument("--output", required=True)
    prep.add_argument("--width", type=int, default=1280)
    for name in ("synthesize", "tune", "benchmark"):
        child = commands.add_parser(name)
        child.add_argument("--manifest", required=True)
        child.add_argument("--output", required=True)
        if name == "tune":
            child.add_argument("--objective", choices=["synthetic_psnr", "real_cer"], default="synthetic_psnr")
        if name == "benchmark":
            child.add_argument("--methods", nargs="+", default=["none", "fixed", "stroke_aware", "docres"])
            child.add_argument("--split", choices=["tuning", "test"], default="tuning")
            child.add_argument("--frozen")
            child.add_argument("--ocr", action="store_true")
            child.add_argument("--max-side", type=int, default=1024)
    report = commands.add_parser("report")
    report.add_argument("--output", required=True, help="Existing benchmark directory")
    return cli


def main():
    cli = parser()
    args = cli.parse_args()
    try:
        if args.command in {"restore", "docres"}:
            source, target = Path(args.input).resolve(), Path(args.output).resolve()
            artifacts_dir = target.with_name(target.stem + "_artifacts")
            if target.suffix.lower() != ".png":
                raise ValueError("Use a lossless .png output")
            if source == target or target.exists() or target.with_suffix(".json").exists() or artifacts_dir.exists():
                raise FileExistsError("Use a new output path; source and existing results are preserved")
            image = read_image(source, grayscale=args.grayscale)
            artifacts = {}
            if args.command == "docres":
                from .docres import DocResShadow
                result = DocResShadow(args.repo, args.weights, args.max_side).run(image)
            else:
                result, artifacts = ShadowModule(load_config(args.config)).run_with_artifacts(image)
            write_image(target, result.image)
            if getattr(args, "artifacts", False):
                artifacts_dir.mkdir(parents=True)
                for name, array in artifacts.items():
                    if name == "gain":
                        np.save(artifacts_dir / "gain.npy", array)
                    else:
                        write_image(artifacts_dir / (name + ".png"), np.clip(array, 0, 1))
            write_json(target.with_suffix(".json"), {"module": result.module, "method": result.method,
                       "input": str(source), "elapsed_ms": result.elapsed_ms, "diagnostics": result.diagnostics})
            print(target)
        elif args.command == "init-capture":
            from .collection import initialize
            print(initialize(args.root, args.pages, not args.no_reuse))
        elif args.command == "inspect":
            from .collection import audit
            value = audit(args.root)
            if args.output:
                path = Path(args.output).resolve()
                if path.exists():
                    raise FileExistsError("Audit output already exists")
                write_json(path, value)
            print(json.dumps(value, ensure_ascii=False, indent=2))
            if not value["ready"]:
                cli.exit(1)
        elif args.command == "report":
            from .report import generate_report
            print(generate_report(args.output))
        else:
            from . import study
            if args.command == "prepare":
                print(study.prepare(args.root, args.output, args.width))
            elif args.command == "synthesize":
                print(study.build_synthetic(args.manifest, args.output))
            elif args.command == "tune":
                print(study.tune(args.manifest, args.output, args.objective))
            else:
                print(study.benchmark(args.manifest, args.output, args.methods, args.split,
                                      args.frozen, args.ocr, args.max_side))
    except ImportError as exc:
        cli.exit(2, f"error: Optional research dependency missing ({exc}); install project research dependencies\n")
    except (OSError, ValueError, TypeError, RuntimeError) as exc:
        cli.exit(2, f"error: {exc}\n")
