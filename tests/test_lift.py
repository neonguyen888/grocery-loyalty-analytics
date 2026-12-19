import pandas as pd
import pytest

from checks import lift_by


def test_lift_by_group_counts_and_difference():
    df = pd.DataFrame({"g": ["a"] * 4 + ["b"] * 4, "is_treated": [1, 1, 0, 0] * 2, "y": [1, 1, 1, 0, 0, 1, 0, 1]})
    a, b = lift_by(df, "g").to_dict("records")
    assert (a["clients"], a["control_rate"], a["sms_rate"], a["lift"]) == (4, 0.5, 1.0, 0.5)
    assert b["lift"] == pytest.approx(0) and b["low"] < 0 < b["high"]
