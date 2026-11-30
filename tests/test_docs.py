from __future__ import annotations

import json
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARTIFACTS = os.path.join(ROOT, "artifacts")

DOCS = (
    "README.md",
    "ARTICLE.md",
    "docs/results.md",
    "docs/references.md",
    "docs/method.md",
    "docs/preregistration.md",
)

# These strings are the published headline. They are asserted against the
# committed summaries in test_headline.py; here we only require that the two
# reader-facing documents actually print them, so a docs rewrite cannot quietly
# drop the headline or replace it with a stale number.
HEADLINE_ANCHORS = ("81.31", "2.09", "47.9%", "9.1%", "0.06%", "4,000")


def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


def _manifest(root=ARTIFACTS):
    with open(os.path.join(root, "manifest.json"), encoding="utf-8") as fh:
        return json.load(fh)


def test_prereg_sha_in_manifest():
    sha = subprocess.run(
        ["git", "log", "-1", "--format=%H", "--", "docs/preregistration.md"],
        capture_output=True,
        text=True,
        check=True,
        cwd=ROOT,
    ).stdout.strip()
    assert _manifest()["prereg_commit"] == sha


def test_no_placeholders():
    for rel in DOCS:
        text = _read(rel)
        assert "{{" not in text and "}}" not in text, rel
        assert "TODO" not in text and "TBD" not in text, rel


def test_referenced_figures_exist():
    """Every figure named in the docs must be a committed PNG.

    Catches a renamed or missing figure, and a figure reference added in prose
    that no run produced. The seven spec figures are all referenced.
    """
    pattern = re.compile(r"fig_[a-z_]+\.png")
    seen = set()
    for rel in ("README.md", "ARTICLE.md", "docs/results.md"):
        seen.update(pattern.findall(_read(rel)))
    assert len(seen) == 7, sorted(seen)
    figures = os.path.join(ARTIFACTS, "figures")
    for name in sorted(seen):
        path = os.path.join(figures, name)
        assert os.path.exists(path), name
        assert os.path.getsize(path) > 20_000, name


def test_article_length():
    text = _read("ARTICLE.md")
    words = len(text.split())
    assert 2500 <= words <= 3500, f"ARTICLE.md has {words} words"


def test_headline_numbers_in_article_and_readme():
    for rel in ("ARTICLE.md", "README.md"):
        text = _read(rel)
        missing = [anchor for anchor in HEADLINE_ANCHORS if anchor not in text]
        assert not missing, (rel, missing)


def test_required_links_present():
    readme = _read("README.md")
    for target in ("ARTICLE.md", "docs/preregistration.md", "docs/results.md", "LICENSE"):
        assert target in readme, target


def test_no_machine_paths_in_docs():
    for rel in DOCS:
        assert "/home/" not in _read(rel), rel
        assert "C:\\\\Users" not in _read(rel), rel
