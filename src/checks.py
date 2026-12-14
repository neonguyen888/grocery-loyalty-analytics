"""Statistics for the SMS experiment: was the split random, and what did the SMS do?"""
import math
import statistics

import numpy as np


def srm_pvalue(n_treat: int, n_ctrl: int, expected_share: float = 0.5) -> float:
    """Sample ratio mismatch: chi-square p-value (1 df) for the treatment/control counts."""
    n = n_treat + n_ctrl
    exp_t, exp_c = n * expected_share, n * (1 - expected_share)
    chi2 = (n_treat - exp_t) ** 2 / exp_t + (n_ctrl - exp_c) ** 2 / exp_c
    return math.erfc(math.sqrt(chi2 / 2))  # survival function of chi-square with 1 df


def smd(a, b) -> float:
    """Standardised mean difference. |SMD| < 0.1 is the usual bar for 'balanced'."""
    a = [x for x in a if x == x]  # drop NaN
    b = [x for x in b if x == x]
    if len(a) < 2 or len(b) < 2:
        return math.nan
    pooled_sd = math.sqrt((statistics.variance(a) + statistics.variance(b)) / 2)
    return 0.0 if pooled_sd == 0 else (statistics.fmean(a) - statistics.fmean(b)) / pooled_sd


def diff_ci(treat, ctrl, z: float = 1.96) -> dict:
    """Difference in means (treat - ctrl) with a normal 95% CI and two-sided p-value.
    Works for 0/1 outcomes (a rate difference) and for CUPED-adjusted ones."""
    t, c = np.asarray(treat, float), np.asarray(ctrl, float)
    diff = t.mean() - c.mean()
    se = math.sqrt(t.var(ddof=1) / len(t) + c.var(ddof=1) / len(c))
    return {"diff": diff, "se": se, "low": diff - z * se, "high": diff + z * se,
            "p": math.erfc(abs(diff / se) / math.sqrt(2))}


def cuped(y, x):
    """CUPED: subtract the part of y that a pre-period covariate x predicts.
    Same mean, smaller variance, so a tighter CI for the same experiment."""
    y, x = np.asarray(y, float), np.asarray(x, float)
    var_x = x.var(ddof=1)
    if var_x == 0:
        return y
    theta = np.cov(x, y)[0, 1] / var_x
    return y - theta * (x - x.mean())
