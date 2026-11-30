from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARTIFACTS = os.path.join(ROOT, "artifacts")

# The manifest pins the campaign's preregistration commit. The file digest is a
# second, history-independent pin: a depth-1 clone has the working tree but not
# the commit object, so the content check still works there while the ancestry
# check is skipped with an explicit message. CI checks out full history.
PREREG_COMMIT = "516632163ba94825d2bfc999b5e03cef4caa9023"
PREREG_FILE_SHA256 = "34dae48bbcb53f7c27e3fa27037582c6db0ac7dd7c093bc5ff00e2a50aba52b5"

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


def _git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=ROOT)


def test_prereg_commit_frozen_and_file_unchanged():
    """The manifest commit and the file content are both pinned.

    This is the shallow-clone-safe half of the check: it never asks git for
    history, so it catches a silently edited preregistration on any checkout.
    """
    assert _manifest()["prereg_commit"] == PREREG_COMMIT
    digest = hashlib.sha256(_read("docs/preregistration.md").encode("utf-8")).hexdigest()
    assert digest == PREREG_FILE_SHA256, (
        "docs/preregistration.md no longer matches the frozen campaign copy; "
        "rerun the campaign instead of editing the digest"
    )


def test_prereg_commit_in_history():
    """Prove the manifest commit exists, precedes HEAD, and holds this file."""
    shallow = _git("rev-parse", "--is-shallow-repository").stdout.strip()
    if shallow == "true":
        pytest.skip(
            "shallow clone: full history required to verify prereg ancestry; "
            "CI uses actions/checkout with fetch-depth: 0"
        )
    exists = _git("cat-file", "-e", f"{PREREG_COMMIT}^{{commit}}")
    assert exists.returncode == 0, (
        "manifest prereg commit is missing from history; fetch full history "
        "or rerun the campaign"
    )
    ancestor = _git("merge-base", "--is-ancestor", PREREG_COMMIT, "HEAD")
    assert ancestor.returncode == 0, "manifest prereg commit is not an ancestor of HEAD"
    shown = _git("show", f"{PREREG_COMMIT}:docs/preregistration.md")
    assert shown.returncode == 0
    digest = hashlib.sha256(shown.stdout.encode("utf-8")).hexdigest()
    assert digest == PREREG_FILE_SHA256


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


def test_abstract_length():
    text = _read("ARTICLE.md")
    match = re.search(r"## Abstract\n\n(.*?)\n\n##", text, re.S)
    assert match, "ARTICLE.md has no delimited Abstract section"
    words = len(match.group(1).split())
    assert words <= 200, f"ARTICLE.md abstract has {words} words"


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
