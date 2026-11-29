from __future__ import annotations

import os

import pytest

from spadescal.analysis import build_artifacts
from spadescal.experiment import base_config, run
from spadescal.figures import FIGURES, make_all
from spadescal.report import build


@pytest.fixture(scope="module")
def artifact_tree(tmp_path_factory):
    root = tmp_path_factory.mktemp("artifacts")
    config = base_config(smoke=True, workers=1, out="unused")
    config.update(
        {
            "n_boards": 8,
            "K_bid": 64,
            "n_r4": 0,
            "n_r5": 0,
            "n_r6": 0,
            "bootstrap_B": 100,
        }
    )
    result = run(config)
    build_artifacts(result, str(root), "pytest", workers=1)
    figures = root / "figures"
    make_all(str(root / "summaries"), str(figures))
    report = build(str(root), str(root / "reports"))
    return root, figures, report


def test_all_figures_written(artifact_tree):
    _, figures, _ = artifact_tree
    for name in FIGURES:
        path = figures / name
        assert path.exists(), name
        assert path.stat().st_size > 20_000, name


def test_figure_dpi_300(artifact_tree):
    _, figures, _ = artifact_tree
    for name in FIGURES:
        data = (figures / name).read_bytes()
        idx = data.find(b"pHYs")
        assert idx > 0, name
        ppu_x = int.from_bytes(data[idx + 4 : idx + 8], "big")
        dpi = ppu_x * 0.0254
        assert abs(dpi - 300) < 1.5, (name, dpi)


def test_no_external_urls_in_report(artifact_tree):
    _, _, report = artifact_tree
    text = open(report, encoding="utf-8").read().lower()
    assert "http://" not in text
    assert "https://" not in text
    assert "//cdn" not in text
    assert "<script src" not in text


def test_report_size_under_2mb(artifact_tree):
    _, _, report = artifact_tree
    assert os.path.getsize(report) < 2_000_000
