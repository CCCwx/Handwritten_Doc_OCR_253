import json

import numpy as np
import pytest

from framework.io import read_image, write_image, write_json
from geometry_correction import GeometryConfig
from geometry_correction.cli import main
from geometry_correction.study import benchmark, load_manifest, mapped_line_crops, smoke, synthesize
from .test_geometry import scene, fixture_page


def test_hough_fallback_recovers_a_broken_boundary():
    from geometry_correction import GeometryModule
    image, corners = scene()
    midpoint = (corners[0] + corners[1]) / 2
    x, y = np.rint(midpoint).astype(int)
    image[:y + 12, x - 12:x + 12] = .95
    base = GeometryModule(GeometryConfig(method="contour")).run(image)
    improved = GeometryModule(GeometryConfig()).run(image)
    assert base.diagnostics["status"] == "skipped"
    assert improved.diagnostics["status"] == "rectified"
    assert improved.diagnostics["source"].startswith("hough")
    assert improved.diagnostics["fallback_attempted"]
    assert np.linalg.norm(np.asarray(improved.diagnostics["corners_input_xy"]) - corners, axis=1).mean() < 5


def test_clipped_corner_is_not_replaced_by_an_internal_text_edge():
    from geometry_correction import GeometryModule
    from geometry_correction.study import project_page
    corners = np.array([[-40, 35], [360, 75], [400, 355], [50, 330]], dtype=float)
    image, _ = project_page(fixture_page(True), corners, (400, 460))
    result = GeometryModule().run(image)
    assert result.diagnostics["status"] == "skipped"
    np.testing.assert_array_equal(result.image, image)


def test_manifest_rejects_duplicate_ids_and_page_leakage(tmp_path):
    row = {"sample_id": "a", "page_id": "p", "split": "tuning", "input": "page.png"}
    for second in (row, dict(row, sample_id="b", split="test"), dict(row, sample_id="../escape")):
        write_json(tmp_path / "manifest.json", {"records": [row, second]})
        with pytest.raises(ValueError):
            load_manifest(tmp_path / "manifest.json")


def test_missing_crops_keep_line_indices():
    image = fixture_page()
    polygons = [[[20, 20], [100, 20], [100, 45], [20, 45]],
                [[-10, 20], [100, 20], [100, 45], [-10, 45]]]
    crops, missing = mapped_line_crops(image, polygons, np.eye(3))
    assert crops[0] is not None and crops[1] is None
    assert missing == [1]


def test_geometry_only_benchmark_reports_lost_lines_and_keeps_failed_inputs(tmp_path):
    write_image(tmp_path / "page.png", fixture_page(True))
    inside = [[20, 20], [100, 20], [100, 45], [20, 45]]
    outside = [[-10, 20], [100, 20], [100, 45], [-10, 45]]
    rows = [{"sample_id": "visible", "page_id": "p1", "split": "tuning", "input": "page.png",
             "line_polygons": [inside, outside]},
            {"sample_id": "failed", "page_id": "p2", "split": "tuning", "input": "absent.png",
             "line_polygons": [inside]}]
    write_json(tmp_path / "manifest.json", {"records": rows})
    output = benchmark(tmp_path / "manifest.json", tmp_path / "run", methods=["none"])
    report = json.loads((output / "results.json").read_text())
    assert report["records"][0]["missing_line_indices"] == [1]
    assert report["records"][1]["missing_line_indices"] == [0]
    assert report["summary"][0]["annotated_line_count"] == 3
    assert report["summary"][0]["retained_line_count"] == 1
    assert report["summary"][0]["line_crop_availability"] == pytest.approx(1 / 3)
    assert all(row["cer"] is None for row in report["records"])


def test_cli_preserves_source_and_existing_outputs(tmp_path, monkeypatch):
    image, _ = scene(True)
    source, target = tmp_path / "input.png", tmp_path / "out.png"
    write_image(source, image)
    original = source.read_bytes()
    monkeypatch.setattr("sys.argv", ["rectify", "restore", "--input", str(source), "--output", str(target),
                                    "--aspect-ratio", str(220 / 300), "--long-side", "300", "--artifacts"])
    main()
    assert read_image(target).shape == (300, 220, 3)
    assert (tmp_path / "out_artifacts/valid_mask.png").exists()
    assert source.read_bytes() == original
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2


def test_benchmark_keeps_errors_and_refuses_overwrite(tmp_path):
    image, corners = scene()
    write_image(tmp_path / "scene.png", image)
    records = [{"sample_id": "valid", "page_id": "p1", "split": "test", "input": "scene.png", "corners": corners.tolist()},
               {"sample_id": "missing", "page_id": "p2", "split": "test", "input": "missing.png"}]
    manifest = tmp_path / "manifest.json"
    write_json(manifest, {"records": records})
    output = benchmark(manifest, tmp_path / "run", GeometryConfig(output_long_side=300), methods=["none", "confidence_guided"], split="test")
    result = json.loads((output / "results.json").read_text())
    assert len(result["records"]) == 4
    assert all(s["errors"] == 1 for s in result["summary"])
    assert (output / "REPORT.html").exists()
    with pytest.raises(FileExistsError):
        benchmark(manifest, output, split="test")


def test_synthetic_variants_keep_split_and_exact_inverse(tmp_path):
    write_image(tmp_path / "page.png", fixture_page(True))
    write_json(tmp_path / "clean.json", {"records": [{"sample_id": "p1", "page_id": "p1", "split": "test", "input": "page.png"}]})
    path = synthesize(tmp_path / "clean.json", tmp_path / "synthetic", long_side=300)
    records = load_manifest(path)
    assert len(records) == 3 and {r["split"] for r in records} == {"test"}
    from geometry_correction.transforms import image_corners, map_points
    for row in records:
        reference = read_image(row["reference"])
        projected = map_points(image_corners(reference.shape), row["H_reference_to_input"])
        np.testing.assert_allclose(projected, row["corners"], atol=1e-6)


def test_missing_ocr_assets_fail_before_creating_results(tmp_path):
    write_json(tmp_path / "m.json", {"records": [{"sample_id": "p1", "page_id": "p1", "split": "test", "input": "p.png"}]})
    with pytest.raises(FileNotFoundError, match="no download"):
        benchmark(tmp_path / "m.json", tmp_path / "run", split="test", ocr_path=tmp_path / "no-weights")
    assert not (tmp_path / "run").exists()


def test_ocr_missing_lines_and_failed_images_stay_in_denominator(tmp_path, monkeypatch):
    import framework.ocr
    class FakeOCR:
        metadata = {"test_double": True}
        def __init__(self, path):
            pass
        def predict(self, crops):
            return ["hello"] * len(crops)
    monkeypatch.setattr(framework.ocr, "FixedTrOCR", FakeOCR)
    image = fixture_page(True)
    write_image(tmp_path / "p.png", image)
    (tmp_path / "local-model").mkdir()
    polygon = [[20, 20], [100, 20], [100, 45], [20, 45]]
    clipped = [[-20, 20], [100, 20], [100, 45], [-20, 45]]
    rows = [{"sample_id": "good", "page_id": "p1", "split": "test", "input": "p.png",
             "transcript_verified": True, "lines": ["hello", "world"], "line_polygons": [polygon, clipped]},
            {"sample_id": "unreadable", "page_id": "p2", "split": "test", "input": "missing.png",
             "transcript_verified": True, "lines": ["hello"], "line_polygons": [polygon]}]
    write_json(tmp_path / "m.json", {"records": rows})
    output = benchmark(tmp_path / "m.json", tmp_path / "run", methods=["none"], split="test", ocr_path=tmp_path / "local-model")
    report = json.loads((output / "results.json").read_text())
    assert report["summary"][0]["char_count"] == 15
    assert report["summary"][0]["char_errors"] == 10
    assert report["records"][0]["missing_line_indices"] == [1]
    assert report["records"][1]["status"] == "error"
