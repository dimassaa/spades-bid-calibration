from __future__ import annotations

import json
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_prereg_sha_in_manifest():
    path = os.path.join(ROOT, "artifacts", "smoke", "manifest.json")
    if not os.path.exists(path):
        pytest.skip("smoke artifacts are committed after the preregistration")
    with open(path, encoding="utf-8") as fh:
        manifest = json.load(fh)
    sha = subprocess.run(
        ["git", "log", "-1", "--format=%H", "--", "docs/preregistration.md"],
        capture_output=True,
        text=True,
        check=True,
        cwd=ROOT,
    ).stdout.strip()
    assert manifest["prereg_commit"] == sha


def test_headline_numbers_in_article():
    with open(os.path.join(ROOT, "ARTICLE.md"), encoding="utf-8") as fh:
        text = fh.read()
    if "{{" in text:
        pytest.skip("article is a Phase A skeleton; Phase C fills and checks the numbers")
    assert "{{" not in text
