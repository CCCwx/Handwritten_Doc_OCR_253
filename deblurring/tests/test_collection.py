import json
from pathlib import Path
import shutil

import numpy as np
import pytest

from deblurring.collection import audit, export_manifests, initialize
from deblurring.experiments import read_manifest, synthesize
from framework.io import write_image


def fill_dummy_photos(root):
    """Synthetic test fixtures, never marked as actual experimental data."""
    path = root / "collection.json"
    metadata = json.loads(path.read_text(encoding="utf-8"))
    rng = np.random.default_rng(253)
    for page in metadata["pages"]:
        for name in [page["clean"]] + [capture["input"] for capture in page["captures"]]:
            write_image(root / name, rng.random((32, 48), dtype=np.float32))
    return metadata


def test_initial_kit_lists_only_missing_work_and_preserves_existing_files(tmp_path):
    initialize(str(tmp_path))
    report = audit(str(tmp_path))
    assert report["expected_photos"] == 21
    assert report["readable_photos"] == 0
    assert not report["ready_for_export"]
    assert len(report["issues"]) == 24  # 21 missing photos + three unverified transcripts
    with pytest.raises(FileExistsError):
        initialize(str(tmp_path))
    with pytest.raises(ValueError, match="not ready"):
        export_manifests(str(tmp_path), str(tmp_path/"export"))


def test_export_real_images_unaligned_and_preserve_transcripts_in_synthetic_data(tmp_path):
    initialize(str(tmp_path/"capture"))
    source = tmp_path/"capture"
    metadata = fill_dummy_photos(source)
    assert len(audit(str(source))["issues"]) == 3
    for page in metadata["pages"]:
        page["transcript_verified"] = True  # Test-only fixture confirmation.
    (source/"collection.json").write_text(json.dumps(metadata), encoding="utf-8")
    assert audit(str(source))["ready_for_export"]
    result = export_manifests(str(source), str(tmp_path/"manifests"))
    clean = read_manifest(result/"clean.jsonl")
    real = read_manifest(result/"real_unaligned.jsonl")
    assert len(clean) == 3 and len(real) == 18
    assert all(row["aligned"] is False for row in real)
    assert all(Path(row["transcript"]).is_file() for row in clean)
    generated = synthesize(str(result/"clean.jsonl"), str(tmp_path/"synthetic"),
                           sigmas=[1.2], motion_lengths=[], motion_angles=[0], noise_std=0, seed=253)
    rows = read_manifest(generated)
    assert {row["split"] for row in rows} == {"tuning", "test"}
    assert all(row["transcript_verified"] and row["writer_id"] == "writer1" for row in rows)
    assert all(Path(row["transcript"]).is_file() for row in rows)


def test_duplicate_photo_bytes_are_flagged(tmp_path):
    initialize(str(tmp_path))
    metadata = fill_dummy_photos(tmp_path)
    first, second = metadata["pages"][:2]
    shutil.copyfile(tmp_path/first["clean"], tmp_path/second["clean"])
    assert any("identical photo" in issue for issue in audit(str(tmp_path))["issues"])


def test_path_escape_and_premature_alignment_are_rejected(tmp_path):
    initialize(str(tmp_path))
    source = tmp_path/"collection.json"
    metadata = json.loads(source.read_text(encoding="utf-8"))
    metadata["pages"][0]["clean"] = "../outside.png"
    source.write_text(json.dumps(metadata), encoding="utf-8")
    with pytest.raises(ValueError, match="within"):
        audit(str(tmp_path))
    metadata["pages"][0]["clean"] = "writer1-p01/clean.jpg"
    metadata["pages"][0]["captures"][0]["aligned"] = True
    source.write_text(json.dumps(metadata), encoding="utf-8")
    with pytest.raises(ValueError, match="aligned=false"):
        audit(str(tmp_path))
