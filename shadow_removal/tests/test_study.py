import json
from pathlib import Path

import numpy as np
import pytest

from framework.io import write_image, write_json
from shadow_removal.collection import audit, initialize, read_collection
from shadow_removal.study import benchmark, load_manifest, manifest_digest


def test_capture_template_missing_files_and_no_overwrite(tmp_path):
    initialize(tmp_path, pages=3, seed_deblur=False)
    value = audit(tmp_path)
    assert not value["ready"] and value["photo_count"] == 12
    assert value["readable_count"] == 0
    with pytest.raises(FileExistsError):
        initialize(tmp_path, pages=3, seed_deblur=False)


def test_capture_paths_cannot_escape_root(tmp_path):
    initialize(tmp_path, pages=3, seed_deblur=False)
    path = tmp_path / "collection.json"
    value = json.loads(path.read_text())
    value["pages"][0]["clean"] = "../outside.jpg"
    write_json(path, value)
    with pytest.raises(ValueError, match="inside"):
        read_collection(tmp_path)


def manifest(tmp_path):
    write_image(tmp_path / "input.png", np.full((60, 80, 3), .8, np.float32))
    records = [{"sample_id": "p1-clear", "page_id": "p1", "input": "input.png", "reference": "input.png",
                "kind": "clear", "split": "tuning", "aligned": True}]
    path = tmp_path / "records.json"
    write_json(path, {"records": records})
    return path, records


def test_page_leakage_rejected(tmp_path):
    path, records = manifest(tmp_path)
    records.append(dict(records[0], sample_id="other", split="test"))
    write_json(path, {"records": records})
    with pytest.raises(ValueError, match="leakage"):
        load_manifest(path)


def test_test_requires_frozen_and_digest_detects_changed_image(tmp_path):
    path, records = manifest(tmp_path)
    with pytest.raises(ValueError, match="frozen"):
        benchmark(path, tmp_path / "eval", ["none"], split="test")
    before = manifest_digest(load_manifest(path))
    write_image(tmp_path / "input.png", np.full((60, 80, 3), .7, np.float32))
    assert manifest_digest(load_manifest(path)) != before


def test_real_unaligned_metrics_are_missing_and_report_is_offline(tmp_path):
    path, records = manifest(tmp_path)
    records[0].update(kind="real_shadow", aligned=False)
    write_json(path, {"records": records})
    result = benchmark(path, tmp_path / "eval", ["none", "fixed"])
    rows = json.loads(result.read_text())["rows"]
    assert all(r["psnr_db"] is None and r["ssim"] is None for r in rows)
    assert (result.parent / "REPORT.html").is_file()
    assert "data:image/png;base64," in (result.parent / "REPORT.html").read_text()


def test_ocr_refuses_unreviewed_transcript(tmp_path):
    path, records = manifest(tmp_path)
    with pytest.raises(ValueError, match="reviewed"):
        benchmark(path, tmp_path / "eval", ["none"], ocr=True)


def test_shared_ocr_and_metrics_compatibility():
    from framework.ocr import FixedTrOCR, recognition_metrics
    from deblurring.models import FixedTrOCR as LegacyOCR
    from deblurring.experiments import image_metrics as legacy_metrics
    from framework.metrics import image_metrics
    assert LegacyOCR is FixedTrOCR
    assert legacy_metrics is image_metrics
    result = recognition_metrics(["Hello, world!"], ["hello world"])
    assert result["cer"] == 0 and result["wer"] == 0


def test_prepare_and_synthesize_preserve_rgb_and_page_splits(tmp_path):
    from shadow_removal.study import prepare, build_synthetic
    root = tmp_path / "captures"
    initialize(root, pages=3, seed_deblur=False)
    collection = read_collection(root)
    for i, page in enumerate(collection["pages"]):
        clean = np.full((400, 300, 3), [.91 + i * .01, .95, .88], np.float32)
        for y in range(35, 340, 55):
            for x in range(25, 265, 20):
                clean[y:y+12, x:x+4] = .15
        write_image(root / page["clean"], clean)
        for j, capture in enumerate(page["captures"]):
            write_image(root / capture["input"], clean * (.9 - j * .1))
    supplied = [[20, y-2, 270, y+15] for y in range(35, 340, 55)]
    collection["pages"][0]["clean_line_boxes"] = supplied
    collection["pages"][0]["captures"][0].update(crop=[0, 0, 1, .9], line_boxes=supplied)
    write_json(root / "collection.json", collection)
    assert audit(root)["ready"]
    prepared = prepare(root, tmp_path / "prepared", width=300)
    rows = load_manifest(prepared)
    assert len(rows) == 12
    from framework.io import read_image
    rgb = read_image(rows[0]["input"])
    assert not np.array_equal(rgb[..., 0], rgb[..., 1])
    assert len(rows[0]["line_boxes"]) == 6
    assert rows[0]["line_boxes"] == supplied
    assert rows[0]["writer"] == "writer1"
    assert read_image(rows[1]["input"]).shape[:2] == (360, 300)
    generated = build_synthetic(prepared, tmp_path / "synthetic")
    variants = load_manifest(generated)
    assert len(variants) == 33
    assert sum(row["kind"] == "synthetic" for row in variants) == 21
    for row in variants:
        assert row["split"] == ("test" if row["page_id"].endswith("03") else "tuning")


def test_window_ablation_preserves_other_switches_and_baseline_is_fixed():
    from dataclasses import asdict
    from shadow_removal.api import ShadowConfig
    from shadow_removal.study import variants
    config = ShadowConfig(stroke_multiplier=10, smooth_sigma=1.5)
    choices = variants(config)
    expected = asdict(config)
    expected["adaptive_window"] = False
    assert asdict(choices["no_adaptive_window"]) == expected
    assert choices["fixed"].window == 31 and choices["fixed"].smooth_sigma == 3


def test_real_cer_tuning_never_recognizes_heldout(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from shadow_removal import study
    import framework.ocr
    write_image(tmp_path / "tuning.png", np.full((40, 60, 3), .8, np.float32))
    write_image(tmp_path / "heldout.png", np.full((40, 60, 3), .2, np.float32))
    common = dict(reference="tuning.png", aligned=True, page_id="p1", split="tuning")
    records = [dict(common, sample_id="synth", kind="synthetic", input="tuning.png"),
               dict(common, sample_id="real", kind="real_shadow", input="tuning.png",
                    transcript_verified=True, lines=["hello"], line_boxes=[[0, 0, 60, 40]]),
               dict(sample_id="secret", page_id="p2", split="test", kind="real_shadow",
                    input="heldout.png", transcript_verified=False)]
    path = tmp_path / "records.json"
    write_json(path, {"records": records})
    calls = []
    class FakeOCR:
        metadata = {"test_double": True}
        def predict(self, crops):
            calls.append(crops)
            assert len(crops) == 1 and np.allclose(crops[0], .8)
            return ["hello"]
    class IdentityRestorer:
        def __init__(self, config):
            pass
        def run(self, image):
            return SimpleNamespace(image=image)
    monkeypatch.setattr(framework.ocr, "FixedTrOCR", FakeOCR)
    monkeypatch.setattr(study, "ShadowModule", IdentityRestorer)
    result = study.tune(path, tmp_path / "tuned", objective="real_cer")
    saved = json.loads(result.read_text())
    assert len(calls) == 4 and saved["tuning_pages"] == ["p1"]
    assert all(row["real_cer"] == 0 for row in saved["search"])
    assert all(pred["sample_id"] == "real" for row in saved["search"] for pred in row["predictions"])


def test_real_cer_tuning_requires_reviewed_tuning_annotations(tmp_path):
    from shadow_removal.study import tune
    path, rows = manifest(tmp_path)
    rows[0]["kind"] = "synthetic"
    rows.append(dict(rows[0], sample_id="real", kind="real_shadow", transcript_verified=False))
    write_json(path, {"records": rows})
    with pytest.raises(ValueError, match="reviewed"):
        tune(path, tmp_path / "tuned", objective="real_cer")
