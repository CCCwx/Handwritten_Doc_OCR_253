"""Create non-destructive capture templates and audit local photographs."""

import hashlib
import json
from pathlib import Path
import re
import shutil

import numpy as np
from PIL import Image

from framework.io import read_image, write_json
from .api import luminance


PASSAGES = [
    ["A shadow can cross the words without moving the paper.",
     "Please keep every thin pencil stroke clear and separate.",
     "The small letters e and c should remain easy to read.",
     "There are 14 books, 27 notes, and 63 pages on the desk.",
     "A soft light makes the background bright and even.",
     "We will compare each photograph with the actual writing."],
    ["This pencil page belongs to the final shadow test.",
     "The dark boundary passes through several lines of text.",
     "Read the words minimum, running, clear, and close.",
     "Our meeting starts at 8:20 and finishes at 11:45.",
     "A lighter background should not erase a faint mark.",
     "The measured errors will show which method works best."]
]


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def initialize(root="data/shadow_capture_pilot", pages=5, seed_deblur=True):
    root = Path(root).resolve()
    if pages not in {3, 5}:
        raise ValueError("Use 3 or 5 pages")
    if (root / "collection.json").exists():
        raise FileExistsError("collection.json already exists; existing captures are preserved")
    annotations = Path("deblurring/annotations/pilot.json")
    old = json.loads(annotations.read_text(encoding="utf-8"))["pages"] if seed_deblur and annotations.is_file() else {}
    records = []
    for i in range(1, pages + 1):
        page_id = f"writer1-p{i:02d}"
        folder = root / page_id
        folder.mkdir(parents=True, exist_ok=True)
        previous = old.get(page_id)
        lines = previous["lines"] if previous else PASSAGES[(i - 4) % 2]
        clear_source = Path("data/deblur_capture_pilot") / page_id / "clear.jpg"
        reused = bool(previous and clear_source.is_file())
        if reused and (folder / "clear.jpg").exists():
            reused = sha256(folder / "clear.jpg") == sha256(clear_source)
        if reused and not (folder / "clear.jpg").exists():
            shutil.copy2(clear_source, folder / "clear.jpg")
        for name in ("copy_text.txt", "transcript.txt"):
            target = folder / name
            if not target.exists():
                target.write_text("\n".join(lines) + "\n", encoding="utf-8")
        records.append({"page_id": page_id, "writer": "writer1", "device_model": None,
                        "pen": "ink" if i <= 3 else "pencil", "split": "test" if i in {3, 5} else "tuning",
                        "clean": f"{page_id}/clear.jpg", "transcript": f"{page_id}/transcript.txt",
                        "transcript_verified": reused, "rotation_ccw": 90 if reused else 0,
                        "crop": [0, 0, 1, .75] if reused else [0, 0, 1, 1],
                        "clean_reused_from": str(clear_source) if reused else None,
                        "captures": [{"sample_id": f"{page_id}-shadow-s{s}",
                                      "input": f"{page_id}/shadow_s{s}.jpg", "severity": s,
                                      "edge": "unknown", "source": "unknown"} for s in (1, 2, 3)]})
    write_json(root / "collection.json", {"schema": 1, "pages": records,
               "notes": "Nominal severity is not measured physical darkness. Verify actual new handwriting before OCR."})
    return root / "collection.json"


def read_collection(root):
    root = Path(root).resolve()
    value = json.loads((root / "collection.json").read_text(encoding="utf-8-sig"))
    pages = value.get("pages")
    if not isinstance(pages, list) or not pages:
        raise ValueError("collection.json requires nonempty pages")
    ids, samples = set(), set()
    for page in pages:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", page["page_id"]):
            raise ValueError("Invalid page ID")
        if page["page_id"] in ids or page["split"] not in {"tuning", "test"}:
            raise ValueError("Duplicate page or invalid split")
        ids.add(page["page_id"])
        if page["page_id"] + "-clear" in samples:
            raise ValueError("Capture ID collides with a clear reference ID")
        samples.add(page["page_id"] + "-clear")
        if not isinstance(page.get("transcript_verified", False), bool):
            raise ValueError("transcript_verified must be boolean")
        if len(page.get("crop", [])) != 4:
            raise ValueError("crop must be normalized [left,top,right,bottom]")
        a, b, c, d = page["crop"]
        if not 0 <= a < c <= 1 or not 0 <= b < d <= 1:
            raise ValueError("Invalid crop")
        for key in ("clean", "transcript"):
            target = (root / page[key]).resolve()
            if not target.is_relative_to(root):
                raise ValueError("Collection paths must remain inside capture root")
        for capture in page["captures"]:
            if not re.fullmatch(r"[A-Za-z0-9_-]+", capture["sample_id"]):
                raise ValueError("Invalid sample ID")
            if capture["sample_id"] in samples or not (root / capture["input"]).resolve().is_relative_to(root):
                raise ValueError("Duplicate sample or unsafe capture path")
            samples.add(capture["sample_id"])
    return value


def audit(root):
    root = Path(root).resolve()
    collection = read_collection(root)
    rows, errors, warnings = [], [], []
    seen = {}
    for page in collection["pages"]:
        transcript = root / page["transcript"]
        if not transcript.is_file() or not transcript.read_text(encoding="utf-8-sig").strip():
            errors.append(f"Missing/empty transcript: {page['page_id']}")
        if not page.get("transcript_verified"):
            warnings.append(f"Actual handwritten transcript not yet verified: {page['page_id']}")
        if not page.get("device_model"):
            warnings.append(f"Device model unknown: {page['page_id']}")
        captures = [{"input": page["clean"], "sample_id": page["page_id"] + "-clear"}] + page["captures"]
        for capture in captures:
            source = root / capture["input"]
            row = {"page_id": page["page_id"], "sample_id": capture["sample_id"], "path": str(source)}
            if not source.is_file():
                errors.append(f"Missing photo: {capture['input']}")
                row["status"] = "missing"
            else:
                try:
                    with Image.open(source) as image:
                        image.verify()
                    gray = luminance(read_image(source))
                    digest = sha256(source)
                    row.update(status="readable", shape=list(gray.shape), sha256=digest,
                               dark_fraction=float(np.mean(gray <= 2 / 255)),
                               bright_fraction=float(np.mean(gray >= 253 / 255)))
                    if digest in seen:
                        errors.append(f"Duplicate photo: {capture['input']} and {seen[digest]}")
                    seen[digest] = capture["input"]
                    if min(gray.shape) < 600:
                        warnings.append(f"Low resolution: {capture['input']}")
                except (OSError, ValueError) as exc:
                    errors.append(f"Unreadable photo {capture['input']}: {exc}")
                    row["status"] = "unreadable"
            rows.append(row)
    return {"ready": not errors, "ready_for_ocr": not errors and all(p.get("transcript_verified") for p in collection["pages"]),
            "photo_count": len(rows), "readable_count": sum(r["status"] == "readable" for r in rows),
            "errors": errors, "warnings": warnings, "photos": rows,
            "scope": "File integrity and metadata only; visual shadow/focus/line-box review still required"}
