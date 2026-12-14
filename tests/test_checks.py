import math
import statistics

import pytest

from checks import cuped, diff_ci, qini, smd, srm_pvalue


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


def test_diff_ci_by_hand():
    # means 0.6 and 0.5; SE with sample variances = sqrt(.2424/100 + .2525/100) = 0.0704
    t = [1] * 60 + [0] * 40
    c = [1] * 50 + [0] * 50
    r = diff_ci(t, c)
    assert r["diff"] == pytest.approx(0.1)
    assert r["low"] == pytest.approx(0.1 - 1.96 * 0.07, abs=1e-3)
    assert r["high"] == pytest.approx(0.1 + 1.96 * 0.07, abs=1e-3)
    assert r["p"] == pytest.approx(0.155, abs=1e-3)  # z = 0.1/0.0704 = 1.42


def test_cuped_keeps_the_mean_and_cuts_variance():
    x = [1, 2, 3, 4, 5, 6]
    y = [1.1, 2.0, 3.2, 3.9, 5.1, 6.0]  # y tracks x closely
    adj = cuped(y, x)
    assert sum(adj) / 6 == pytest.approx(sum(y) / 6)
    assert statistics.variance(adj) < 0.1 * statistics.variance(y)


def test_cuped_leaves_y_alone_when_x_is_constant():
    assert list(cuped([1, 0, 1], [5, 5, 5])) == [1, 0, 1]


# a: treated buyer, b: treated non-buyer, c: control buyer, d: control non-buyer
QINI_Y, QINI_T = [1, 0, 1, 0], [1, 1, 0, 0]


def test_qini_curve_by_hand():
    # best order a, d, b, c. At k=4: 1 treated buyer - 1 control buyer * (2 treated / 2 control) = 0
    curve, _ = qini(QINI_Y, QINI_T, score=[4, 2, 1, 3])
    assert list(curve) == [1, 1, 1, 0]


def test_qini_coefficient_ranks_a_good_order_above_a_bad_one():
    _, good = qini(QINI_Y, QINI_T, score=[4, 2, 1, 3])
    _, bad = qini(QINI_Y, QINI_T, score=[1, 3, 4, 2])
    assert good == pytest.approx(3 / 16) and bad == pytest.approx(-1.5 / 16)
