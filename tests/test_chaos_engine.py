"""SplitMix64 draws for the morning chaos lesson. No Docker and no judge outcome."""

import math

import pytest

from sre_pca.entropy import (
    STREAMS,
    Session,
    decide_files,
    disk_fraction,
    fires,
    mix,
    width,
)


def test_draws_are_pure_and_widths_stay_in_range():
    for seed in (1, 2):
        for name in STREAMS:
            assert 4 <= width(seed, name) <= 12
            assert fires(seed, name, 1) is fires(seed, name, 1)
            assert disk_fraction(seed, name, 1) == disk_fraction(seed, name, 1)


def test_explicit_fault_draws_are_reproducible_and_independent():
    first = Session(1, dict)
    again = Session(1, dict)
    draws = [first.explicit_draw("poison", n) for n in range(1, 101)]
    assert draws == [again.explicit_draw("poison", n) for n in range(1, 101)]
    assert all(0 <= draw < 1 for draw in draws)
    assert any(first.fires("poison", n) != (draw < 0.1) for n, draw in enumerate(draws, 1))


def test_seeds_disagree_somewhere_in_the_first_256():
    assert any(
        fires(1, name, n) != fires(2, name, n)
        for name in STREAMS
        for n in range(1, 257)
    )


def test_n_zero_raises_and_a_miss_has_no_disk():
    with pytest.raises(ValueError):
        fires(1, "publish_throttle", 0)
    assert disk_fraction(1, "publish_throttle", 1) == 0.0


def test_published_literals_for_seed_1_stream_1():
    assert STREAMS["publish_throttle"] == 1
    assert mix(1, 1, 0) == 0x6078BF180FF8632F
    assert width(1, "publish_throttle") == 4
    word = 0xD11F5A75F7215B2A
    assert mix(1, 1, 1) == word
    assert (word & 0xF) == 0xA
    assert fires(1, "publish_throttle", 1) is False
    fired = 0x732F850A885D2CC0
    assert mix(1, 1, 22) == fired
    assert fires(1, "publish_throttle", 22) is True
    assert ((fired >> 4) & 0xFF) == 204
    assert disk_fraction(1, "publish_throttle", 22) == 205 / 256


def test_width_4_count_is_inside_tolerance_and_not_an_exact_mask():
    observed = sum(fires(1, "publish_throttle", n) for n in range(1, 4097))
    assert observed == 237
    for seed in (1, 2):
        for name in STREAMS:
            sparse = width(seed, name)
            expected = 4096 * 2 ** (-sparse)
            if expected < 32:
                continue
            seen = sum(fires(seed, name, n) for n in range(1, 4097))
            p = 2 ** (-sparse)
            assert abs(seen - expected) <= 4 * math.sqrt(expected * (1 - p))
    poison = sum(fires(1, "poison", n) for n in range(1, 4097))
    assert width(1, "poison") == 12
    assert poison == 0


def test_decide_files_prefers_500_then_429_then_404():
    assert decide_files(True, True, True) == 500
    assert decide_files(False, True, True) == 429
    assert decide_files(False, False, True) == 404
    assert decide_files(False, False, False) is None


def test_seed_hex_round_trip_includes_zero():
    assert f"{0:016x}" == "0000000000000000"
    assert f"{1:016x}" == "0000000000000001"
    assert int("0000000000000001", 16) == 1


def test_close_does_not_repeat_the_same_bucket():
    session = Session(1, lambda: {"n": 0})
    session.update(lambda body: body.__setitem__("n", 1))
    import time

    now = time.time()
    first = session.bins(0, True, now)
    second = session.bins(0, True, now)
    assert len(first) == 1
    assert first[0]["n"] == 1
    assert first[0]["t"] == int(now) // 15 * 15
    assert all(row["t"] != first[0]["t"] or row == first[0] for row in second)
    assert sum(1 for row in second if row["t"] == first[0]["t"]) == 1
