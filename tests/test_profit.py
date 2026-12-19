import pandas as pd
import pytest

from q4_q5_report import break_even_offer, profit, top

# 2 texted clients (one buys, basket 200) and 2 held back (one buys, basket 100): average basket 100 vs 50
SEL = pd.DataFrame({"is_treated": [1, 1, 0, 0], "value": [200.0, 0.0, 100.0, 0.0]})


def test_profit_by_hand():
    # per client: 0.25 * (100 - 50) margin - 2 per text - 5% of the 100 texted basket = 5.5
    assert profit(SEL, 0.05) == pytest.approx(4 * 5.5)


def test_break_even_offer_makes_profit_zero():
    assert break_even_offer(SEL) == pytest.approx(0.105)  # (12.5 - 2) / 100
    assert profit(SEL, break_even_offer(SEL)) == pytest.approx(0)


def test_top_takes_the_highest_scores():
    df = pd.DataFrame({"s": [1, 9, 5, 7]})
    assert list(top(df, df.s, 0.5).s) == [9, 7]
