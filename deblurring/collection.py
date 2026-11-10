"""Prepare and audit a small real-data capture kit; never invent ground truth."""

import argparse
import hashlib
import json
from pathlib import Path
import re

from PIL import Image, ImageOps

from framework.io import write_json


PASSAGES = [
    [
        "I placed my notebook beside the window this morning.",
        "The small letters should remain separate and easy to read.",
        "A thin line can disappear when the camera moves.",
        "The words modern and corner contain narrow strokes.",
        "Please keep the spaces between every pair of words.",
        "There are 12 books, 35 notes, and 68 loose pages.",
        "Can a clear photograph preserve a faint pencil mark?",
        "We will compare each result with the original page.",
    ],
    [
        "Today I wrote these sentences with a sharpened pencil.",
        "Some marks are light while other marks are darker.",
        "The letters e and c have only a small difference.",
        "A short gap may close when the image becomes blurred.",
        "My friend will bring a ruler, a pen, and a notebook.",
        "The meeting begins at 9:15 and ends at 10:30.",
        "We need the exact words, including punctuation marks.",
        "Every photograph must show the same handwritten content.",
    ],
    [
        "This page is reserved for the final test of the system.",
        "Its photographs will not be used to choose parameters.",
        "A camera can lose focus even when the paper is flat.",
        "Motion may merge two thin strokes into a wider shape.",
        "Read the words minimum, running, clear, and close.",
        "The sample numbers are 204, 517, 860, and 932.",
        "Does the restored image make the sentence easier to read?",
        "The measured errors will help us answer that question.",
    ],
]


def initialize(root: str, *, writer: str = "writer1", phone: str = "phone1") -> Path:
    for label in (writer, phone):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", label):
            raise ValueError("writer and phone IDs must contain only letters, digits, _ or -")
    target = Path(root).resolve()
    if target.exists() and any(target.iterdir()):
        raise FileExistsError("Choose an empty capture directory; existing photos are preserved")
    target.mkdir(parents=True, exist_ok=True)
    pages = []
    for index, lines in enumerate(PASSAGES, 1):
        page_id = f"{writer}-p{index:02d}"
        folder = target / page_id
        folder.mkdir()
        text = "\n".join(lines) + "\n"
        (folder / "copy_text.txt").write_text(text, encoding="utf-8")
        (folder / "transcript.txt").write_text(text, encoding="utf-8")
        captures = []
        for kind in ("defocus", "motion"):
            for severity in (1, 2, 3):
                captures.append({"sample_id": f"{page_id}-{phone}-{kind}-s{severity}",
                                 "phone_id": phone, "kind": kind, "severity": severity,
                                 "input": f"{page_id}/{kind}_s{severity}.jpg", "aligned": False})
        pages.append({"page_id": page_id, "writer_id": writer, "phone_id": phone,
                      "split": "tuning" if index < 3 else "test",
                      "writing_tool": "pencil" if index == 2 else "pen",
                      "clean": f"{page_id}/clean.jpg", "transcript": f"{page_id}/transcript.txt",
                      "transcript_verified": False, "captures": captures})
    write_json(target / "collection.json", {"schema_version": 1, "pages": pages})
    (target / "START_HERE.txt").write_text(
        "Pilot capture kit: 3 pages, 21 photos, one phone.\n"
        "Read deblurring/COLLECTION.md in the project for full instructions.\n"
        "1. Handwrite each copy_text.txt, preserving its eight line breaks.\n"
        "2. Page 2: pencil. Pages 1 and 3: pen.\n"
        "3. Capture clean.jpg, defocus_s1/s2/s3.jpg, motion_s1/s2/s3.jpg.\n"
        "4. Correct transcript.txt to match what you ACTUALLY wrote.\n"
        "5. Only after checking, set transcript_verified to true in collection.json.\n"
        "6. Run python -m deblurring.collection audit --root THIS_DIRECTORY.\n"
        "Photos remain unaligned; do not mark them aligned without registration.\n"
        "Names/extensions can be edited in collection.json. Do not just rename HEIC as JPG.\n"
        "Page 3 is test data: do not use it to tune restoration.\n",
        encoding="utf-8")
    return target


def _local_path(root: Path, value: str) -> Path:
    if not isinstance(value, str) or not value:
        raise ValueError("Collection paths must be nonempty strings")
    target = (root / value).resolve()
    if not target.is_relative_to(root):
        raise ValueError(f"Path must stay within the capture directory: {value}")
    return target


def audit(root: str) -> dict:
    target = Path(root).resolve()
    data = json.loads((target / "collection.json").read_text(encoding="utf-8-sig"))
    if data.get("schema_version") != 1 or not isinstance(data.get("pages"), list) or not data["pages"]:
        raise ValueError("Expected schema_version=1 and a nonempty pages list")
    issues, warnings, inspected = [], [], []
    seen_ids, seen_pages, seen_paths, hashes = set(), set(), set(), {}
    expected_photos = 0
    for page in data["pages"]:
        page_id = page.get("page_id")
        if not isinstance(page_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", page_id):
            raise ValueError("Invalid page_id")
        if page_id in seen_pages:
            raise ValueError(f"Duplicate page_id: {page_id}; use one page record with all its captures")
        seen_pages.add(page_id)
        if page.get("split") not in {"tuning", "test"}:
            raise ValueError(f"Invalid split for {page_id}")
        for name in ("writer_id", "phone_id", "writing_tool"):
            if not isinstance(page.get(name), str) or not page[name].strip():
                issues.append(f"{page_id}: missing {name}")
        transcript = _local_path(target, page["transcript"])
        if not transcript.is_file() or not transcript.read_text(encoding="utf-8-sig").strip():
            issues.append(f"{page_id}: transcript missing or empty")
        if page.get("transcript_verified") is not True:
            issues.append(f"{page_id}: transcript not verified against actual handwriting")
        captures = page.get("captures", [])
        if not isinstance(captures, list) or not captures:
            issues.append(f"{page_id}: no captures listed")
            captures = []
        entries = [("clean", page["clean"])]
        for capture in captures:
            sample_id = capture.get("sample_id")
            if not isinstance(sample_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", sample_id):
                raise ValueError("Invalid sample_id")
            if sample_id in seen_ids:
                raise ValueError(f"Duplicate sample_id: {sample_id}")
            seen_ids.add(sample_id)
            if capture.get("kind") not in {"defocus", "motion"} or capture.get("severity") not in {1, 2, 3}:
                raise ValueError(f"Invalid kind/severity for {sample_id}")
            if not isinstance(capture.get("phone_id"), str) or not capture["phone_id"].strip():
                issues.append(f"{sample_id}: missing phone_id")
            if capture.get("aligned") is not False:
                raise ValueError("Raw capture entries must remain aligned=false; registration belongs in a separate dataset")
            entries.append((sample_id, capture["input"]))
        expected_photos += len(entries)
        for label, relative in entries:
            path = _local_path(target, relative)
            if path in seen_paths:
                issues.append(f"{page_id}/{label}: file path reused by another capture")
            seen_paths.add(path)
            if not path.is_file():
                issues.append(f"{page_id}/{label}: missing photo {relative}")
                continue
            try:
                with Image.open(path) as image:
                    image.load()
                    size = ImageOps.exif_transpose(image).size
                with path.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
            except (OSError, ValueError) as exc:
                issues.append(f"{page_id}/{label}: unreadable image ({exc})")
                continue
            if digest in hashes:
                issues.append(f"{relative}: identical photo bytes already used at {hashes[digest]}")
            else:
                hashes[digest] = relative
            if min(size) < 500:
                warnings.append(f"{relative}: short side <500px; inspect text resolution")
            inspected.append({"page_id": page_id, "label": label, "path": relative,
                              "width": size[0], "height": size[1], "sha256": digest})
    return {"ready_for_export": not issues, "page_count": len(data["pages"]),
            "expected_photos": expected_photos, "readable_photos": len(inspected),
            "issues": issues, "warnings": warnings, "files": inspected,
            "note": "Checks completeness and exact file duplicates, not blur severity, transcript accuracy or alignment"}


def export_manifests(root: str, output: str) -> Path:
    report = audit(root)
    if not report["ready_for_export"]:
        raise ValueError(f"Capture kit is not ready: {len(report['issues'])} issues; run audit first")
    target = Path(output).resolve()
    if target.exists() and any(target.iterdir()):
        raise FileExistsError("Use a new/empty manifest output directory")
    source = Path(root).resolve()
    data = json.loads((source / "collection.json").read_text(encoding="utf-8-sig"))
    clean_rows, real_rows = [], []
    for page in data["pages"]:
        common = {key: page[key] for key in ("page_id", "writer_id", "split", "writing_tool", "transcript_verified")}
        common.update(clean=str(_local_path(source, page["clean"])),
                      transcript=str(_local_path(source, page["transcript"])))
        clean_rows.append({**common, "sample_id": page["page_id"], "phone_id": page["phone_id"]})
        for capture in page["captures"]:
            real_rows.append({**common, "sample_id": capture["sample_id"], "phone_id": capture["phone_id"],
                              "input": str(_local_path(source, capture["input"])), "aligned": False,
                              "source": "real_capture", "blur_type": capture["kind"],
                              "severity_label": capture["severity"]})
    target.mkdir(parents=True, exist_ok=True)
    for name, rows in (("clean.jsonl", clean_rows), ("real_unaligned.jsonl", real_rows)):
        (target / name).write_text("".join(json.dumps(row, ensure_ascii=False)+"\n" for row in rows), encoding="utf-8")
    write_json(target / "audit.json", report)
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("--root", required=True)
    init.add_argument("--writer", default="writer1")
    init.add_argument("--phone", default="phone1")
    check = sub.add_parser("audit")
    check.add_argument("--root", required=True)
    check.add_argument("--report")
    export = sub.add_parser("export")
    export.add_argument("--root", required=True)
    export.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        if args.command == "init":
            print(initialize(args.root, writer=args.writer, phone=args.phone))
        elif args.command == "export":
            print(export_manifests(args.root, args.output))
        else:
            report = audit(args.root)
            if args.report:
                write_json(args.report, report)
            print(f"Photos: {report['readable_photos']}/{report['expected_photos']}; pages: {report['page_count']}")
            for issue in report["issues"]:
                print("TODO:", issue)
            for warning in report["warnings"]:
                print("CHECK:", warning)
            print("READY" if report["ready_for_export"] else "NOT READY")
            if not report["ready_for_export"]:
                raise SystemExit(1)
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    main()
