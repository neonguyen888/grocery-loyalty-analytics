import math

import pytest

from checks import smd, srm_pvalue


def test_srm_balanced_split_passes():
    assert srm_pvalue(50_000, 50_000) == pytest.approx(1.0)


def test_srm_matches_chi_square_by_hand():
    # chi2 = (520-500)^2/500 * 2 = 1.6 -> p = 0.2059 (1 df)
    assert srm_pvalue(520, 480) == pytest.approx(0.2059, abs=1e-4)


def test_srm_flags_a_broken_split():
    assert srm_pvalue(51_000, 49_000) < 0.001


def test_smd_zero_for_identical_groups():
    assert smd([1, 2, 3], [1, 2, 3]) == 0


def test_smd_by_hand():
    # means 2 and 3, both variances 1 -> (3-2)/1 = 1
    assert smd([1, 2, 3], [2, 3, 4]) == pytest.approx(-1.0)


def test_smd_ignores_missing_values():
    assert smd([1, 2, 3, math.nan], [1, 2, 3]) == 0


def test_smd_is_nan_when_a_group_has_under_two_values():
    assert math.isnan(smd([1.0], [1, 2, 3]))
