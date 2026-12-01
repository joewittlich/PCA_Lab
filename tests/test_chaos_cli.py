"""Seed parsing and the judge entry point. No Prometheus."""

import pytest

from sre_pca import chaos_judge, scenario


def test_seed_flag_accepts_decimal_and_sixteen_hex_chars():
    assert scenario._parse_seed("1") == 1
    assert scenario._parse_seed("10") == 10
    assert scenario._parse_seed("0000000000000001") == 1
    assert scenario._parse_seed("0x10") == 16
    assert f"{scenario._parse_seed('1'):016x}" == "0000000000000001"


def test_judge_cli_requires_the_fit_directories():
    with pytest.raises(SystemExit):
        chaos_judge.main([])
