"""Statistics for the SMS experiment: was the split random, and what did the SMS do?"""
import math
import statistics

import numpy as np
import pandas as pd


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
    The mean stays the same and the variance drops, which narrows the CI."""
    y, x = np.asarray(y, float), np.asarray(x, float)
    var_x = x.var(ddof=1)
    if var_x == 0:
        return y
    theta = np.cov(x, y)[0, 1] / var_x
    return y - theta * (x - x.mean())


def qini(y, treated, score):
    """Qini curve: extra buyers gained by texting the top k clients by score, for every k.
    At k, treated buyers minus control buyers scaled up to the treated count.
    The coefficient is the area between the curve and random targeting, divided by n^2."""
    order = np.argsort(-np.asarray(score, float), kind="stable")
    y, t = np.asarray(y, float)[order], np.asarray(treated, float)[order]
    nt, nc = np.cumsum(t), np.cumsum(1 - t)
    yt, yc = np.cumsum(y * t), np.cumsum(y * (1 - t))
    curve = yt - np.divide(yc * nt, nc, out=np.zeros_like(yc), where=nc > 0)
    n = len(y)
    random = np.arange(1, n + 1) / n * curve[-1]
    return curve, float((curve - random).sum() / n**2)


def lift_by(df, col):
    """SMS lift with its 95% CI for each value of col. df needs is_treated and the 0/1 outcome y."""
    rows = []
    for name, g in df.groupby(col):
        sms, ctrl = g.y[g.is_treated == 1], g.y[g.is_treated == 0]
        r = diff_ci(sms, ctrl)
        rows.append({col: name, "clients": len(g), "control_rate": ctrl.mean(), "sms_rate": sms.mean(),
                     "lift": r["diff"], "low": r["low"], "high": r["high"]})
    return pd.DataFrame(rows)
