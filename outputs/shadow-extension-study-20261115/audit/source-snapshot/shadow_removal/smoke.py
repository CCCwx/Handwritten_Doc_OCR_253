"""Development validation on one previously used tuning page, never a final test."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from framework.io import read_image, write_image, write_json
from .study import benchmark, new_directory, tune
from .synthetic import ShadowSpec, synthesize


def run(output, ocr=False, docres=False):
    target = new_directory(output)
    old_path = Path("outputs/deblur-study/prepared/records.json")
    if not old_path.is_file():
        raise FileNotFoundError("This development demo requires the local prior tuning-page preparation; use capture prepare otherwise")
    old = json.loads(old_path.read_text(encoding="utf-8"))
    record = next(r for r in old["records"] if r["page_id"] == "writer1-p01" and r["kind"] == "clear")
    image = read_image(record["input"])
    clean = target / "clean.png"
    write_image(clean, image)
    base = {"sample_id": "writer1-p01-clear", "page_id": "writer1-p01", "split": "tuning", "kind": "clear",
            "input": str(clean), "reference": str(clean), "aligned": True, "pen": "ink",
            "lines": record["lines"], "line_boxes": record["line_boxes"], "transcript_verified": True}
    records = [base]
    for name, spec in [("soft", ShadowSpec(darkness=.65, softness=.04, gradient=.04)),
                       ("hard", ShadowSpec(darkness=.65, softness=0, gradient=.04))]:
        shadow, mask, illumination = synthesize(image, spec)
        filename = target / (name + ".png")
        write_image(filename, shadow)
        write_image(target / (name + "_mask.png"), mask)
        write_image(target / (name + "_illumination.png"), illumination)
        records.append(dict(base, sample_id="writer1-p01-" + name, kind="synthetic", input=str(filename), shadow_spec=asdict(spec)))
    manifest = target / "records.json"
    write_json(manifest, {"records": records, "scope": "One previously seen tuning page; prior grayscale preparation replicated to RGB; not real shadows or color validation"})
    frozen = tune(manifest, target / "tuning")
    methods = ["none", "fixed", "stroke_aware"] + (["docres"] if docres else [])
    result = benchmark(manifest, target / "evaluation", methods, frozen=frozen, ocr=ocr, max_side=512)
    print(result)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", default="outputs/shadow-development-smoke")
    cli.add_argument("--ocr", action="store_true")
    cli.add_argument("--docres", action="store_true")
    args = cli.parse_args()
    run(args.output, args.ocr, args.docres)
