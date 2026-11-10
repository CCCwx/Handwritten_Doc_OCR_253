import json
from pathlib import Path
import subprocess
import sys

import pytest

from framework.io import write_image
from deblurring import DeblurConfig, DeblurModule
from deblurring.experiments import benchmark, calibrate_iterations, read_manifest, synthesize


def make_clean_manifest(tmp_path, stroke_image):
    write_image(tmp_path / "clean.png", stroke_image)
    source = tmp_path / "clean.jsonl"
    source.write_text(json.dumps({"page_id": "writer1-p01", "split": "tuning", "clean": "clean.png"})+"\n", encoding="utf-8")
    return source


def test_manifest_synthesis_benchmark_and_cli(tmp_path, stroke_image):
    source = make_clean_manifest(tmp_path, stroke_image)
    generated = synthesize(str(source), str(tmp_path/"pairs"), sigmas=[1.2], motion_lengths=[],
                          motion_angles=[0], noise_std=.001, seed=253)
    rows = read_manifest(generated)
    assert len(rows) == 1 and rows[0]["page_id"] == "writer1-p01"
    result = benchmark(str(generated), str(tmp_path/"results"), config=DeblurConfig(iterations=10),
                       methods=["rl", "wiener", "adaptive_rl"], psf_source="oracle", split="tuning")
    assert len(result.read_text(encoding="utf-8").splitlines()) == 5
    command = [sys.executable, "-m", "deblurring", "restore", "--input", rows[0]["input"],
               "--output", str(tmp_path/"restored.png"), "--method", "rl", "--sigma", "1.2", "--iterations", "10"]
    completed = subprocess.run(command, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    assert (tmp_path/"restored.json").is_file()
    # Input/previous results must survive accidental reruns.
    assert subprocess.run(command, capture_output=True).returncode != 0


def test_reproducible_synthesis(tmp_path, stroke_image):
    source = make_clean_manifest(tmp_path, stroke_image)
    manifests = [synthesize(str(source), str(tmp_path/name), sigmas=[1.2], motion_lengths=[],
                           motion_angles=[0], noise_std=.01, seed=253) for name in ("a", "b")]
    files = [Path(read_manifest(path)[0]["input"]).read_bytes() for path in manifests]
    assert files[0] == files[1]


def test_page_leakage_is_rejected(tmp_path):
    source = tmp_path/"bad.jsonl"
    rows = [{"sample_id": f"p-{s}", "page_id": "p", "clean": "x.png", "split": s} for s in ["tuning", "test"]]
    source.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
    with pytest.raises(ValueError, match="leakage"):
        read_manifest(source)


def test_calibration_refuses_test_and_reused_pages(tmp_path, stroke_image):
    source = make_clean_manifest(tmp_path, stroke_image)
    manifest = synthesize(str(source), str(tmp_path/"pairs"), sigmas=[1.2], motion_lengths=[],
                          motion_angles=[0], noise_std=0, seed=253)
    table = calibrate_iterations(str(manifest), str(tmp_path/"table.json"), config=DeblurConfig(),
                                 sigmas=[4], candidates=[5, 10])
    payload = json.loads(table.read_text(encoding="utf-8"))
    assert payload["bins"][0]["iterations"] in [5, 10]
    assert payload["page_ids"] == ["writer1-p01"]
    DeblurModule(DeblurConfig(iteration_table=str(table))).run(stroke_image)
    with pytest.raises(ValueError, match="different tv_weight"):
        DeblurModule(DeblurConfig(iteration_table=str(table), tv_weight=.01)).run(stroke_image)
    rows = read_manifest(manifest)
    rows[0]["split"] = "test"
    test_manifest = tmp_path/"test.jsonl"
    test_manifest.write_text(json.dumps(rows[0]), encoding="utf-8")
    with pytest.raises(ValueError, match="refuses"):
        calibrate_iterations(str(test_manifest), str(tmp_path/"illegal.json"), config=DeblurConfig(), sigmas=[4], candidates=[5])
    with pytest.raises(ValueError, match="leakage"):
        benchmark(str(test_manifest), str(tmp_path/"bad-results"), config=DeblurConfig(iteration_table=str(table)),
                  methods=["adaptive_rl"], psf_source="estimated", split="test")
