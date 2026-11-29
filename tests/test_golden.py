from __future__ import annotations

import json
import os

import pytest

from spadescal.golden import contract_ev, golden_table, simulate, write_explorer, write_golden


@pytest.fixture(scope="module")
def table():
    return golden_table()


def test_golden_hands_match_engine(table):
    assert table["seed"] == 20261129
    assert table["K"] == 2000
    assert len(table["hands"]) == 20
    for entry in table["hands"]:
        assert len(entry["hand"]) == 13
        counts = simulate(entry["hand"])
        assert [int(x) for x in counts] == entry["counts"]
        mu = float(counts.mean())
        assert abs(mu - entry["mu"]) <= 1e-4
        ev = [contract_ev(counts, c) for c in range(14)]
        assert max(abs(a - b) for a, b in zip(ev, entry["ev"])) < 1e-9
        assert entry["recommended"] == int(max(range(14), key=lambda c: entry["ev"][c]))


def test_explorer_under_2mb(tmp_path, table):
    summaries = tmp_path / "summaries"
    reports = tmp_path / "reports"
    write_golden(str(summaries), table)
    path = write_explorer(str(summaries), str(reports))
    assert os.path.getsize(path) < 2_000_000


def test_explorer_has_no_external_requests(tmp_path, table):
    summaries = tmp_path / "summaries"
    reports = tmp_path / "reports"
    write_golden(str(summaries), table)
    path = write_explorer(str(summaries), str(reports))
    text = open(path, encoding="utf-8").read().lower()
    for token in ("http://", "https://", "src=", "fetch(", "xmlhttprequest", "<link", "@import"):
        assert token not in text, token
    with open(str(summaries) + "/golden_hands.json", encoding="utf-8") as fh:
        golden = json.load(fh)
    assert "const GOLDEN = " + json.dumps(golden, separators=(",", ":")) in open(path, encoding="utf-8").read()
