import pytest

from spadescal.scoring import RuleError, score_deal

# (id, bids N,E,S,W, tricks N,E,S,W, nil seat or None, g0 NS, expected NS net)
FIXTURES = [
    ("F1", (3, 2, 4, 1), (4, 2, 3, 4), None, 0, 70),
    ("F2", (2, 3, 3, 2), (4, 1, 4, 4), None, 6, 53),
    ("F3", (2, 4, 3, 3), (5, 0, 4, 4), None, 7, -46),
    ("F4", (2, 3, 2, 4), (3, 4, 3, 3), None, 9, -58),
    ("F5", (3, 2, 4, 5), (3, 3, 3, 4), None, 0, -70),
    ("F6", (0, 3, 5, 2), (0, 2, 5, 6), 0, 0, 150),
    ("F7", (0, 5, 5, 3), (1, 3, 5, 4), 0, 0, -50),
    ("F8", (0, 4, 5, 4), (2, 4, 2, 5), 0, 0, -150),
    ("F9", (0, 3, 5, 6), (0, 5, 4, 4), 0, 0, 50),
    ("F10", (5, 3, 5, 4), (6, 0, 7, 0), None, 9, 3),
    ("F11", (0, 4, 6, 3), (1, 2, 7, 3), 0, 9, -139),
    ("F12", (1, 4, 1, 5), (6, 0, 7, 0), None, 9, -169),
    ("F13", (0, 3, 1, 4), (1, 0, 12, 0), 0, 9, -279),
    # F14 is the true reachable bag maximum: the failed nil takes all 13
    # tricks, the numeric partner takes zero, and g0=9 makes 22 bags.
    ("F14", (0, 3, 1, 4), (13, 0, 0, 0), 0, 9, -310),
]


@pytest.mark.parametrize("name,bids,tricks,nil_seat,g0,expected", FIXTURES)
def test_scoring_f1_exact(name, bids, tricks, nil_seat, g0, expected):
    nil = () if nil_seat is None else (nil_seat,)
    result = score_deal(bids, tricks, nil, {"NS": g0, "EW": 0})
    assert result["NS"]["net"] == expected, name


def test_scoring_f1_breakdown_and_carry():
    # F3: contract 5 made for 9 tricks, 4 bags, g0=7 -> penalty, carry 1.
    out = score_deal((2, 4, 3, 3), (5, 0, 4, 4), (), {"NS": 7, "EW": 0})["NS"]
    assert out == {"points": 54, "bags_added": 4, "penalty": 100, "bags_after": 1, "net": -46}
    # F7: the failed nil's trick is excluded from the contract and counted as a bag.
    out = score_deal((0, 5, 5, 3), (1, 3, 5, 4), (0,), {"NS": 0, "EW": 0})["NS"]
    assert out == {"points": -50, "bags_added": 1, "penalty": 0, "bags_after": 1, "net": -50}


def test_scoring_pagat_worked_example():
    # Pagat: 337 points, 7 bags, bid 5. Taking 7 -> 389; 8 -> 290; 9 -> 291.
    for taken, expected in ((7, 389), (8, 290), (9, 291)):
        tricks = (taken, 13 - taken, 0, 0)
        out = score_deal((4, 3, 1, 2), tricks, (), {"NS": 7, "EW": 0})["NS"]
        assert out["net"] == expected - 337


def test_scoring_two_nils_raises():
    with pytest.raises(RuleError):
        score_deal((0, 2, 0, 3), (4, 3, 4, 2), (0, 2), {"NS": 0, "EW": 0})


def test_scoring_bad_bid_raises():
    with pytest.raises(RuleError):
        score_deal((14, 2, 3, 1), (4, 3, 4, 2), (), None)
    with pytest.raises(RuleError):
        score_deal((-1, 2, 3, 1), (4, 3, 4, 2), (), None)


def test_scoring_bad_tricks_raise():
    with pytest.raises(RuleError):
        score_deal((3, 2, 4, 1), (4, 2, 3, 3), (), None)


def test_scoring_nil_seat_must_bid_zero():
    with pytest.raises(RuleError):
        score_deal((4, 2, 3, 1), (4, 2, 3, 4), (0,), None)


def test_scoring_zero_bid_must_be_declared_nil():
    # 0 is nil by rule; a hand-written deal cannot smuggle in a numeric zero.
    with pytest.raises(RuleError):
        score_deal((0, 2, 3, 1), (4, 3, 4, 2), (), {"NS": 0, "EW": 0})
