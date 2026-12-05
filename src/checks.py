"""Statistical checks for the SMS experiment: was the split random?"""
import math
import statistics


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
