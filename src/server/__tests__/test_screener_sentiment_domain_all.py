"""Pins the screener labels produced by the classification PATH that actually writes them.

Asserts `screener_catalog_enricher.resolve_screener_defaults` (which routes through
`classify_screener` -- the function `scripts/reclassify_screener_sentiments_all.py` uses to
write `screener_catalog.signal_bias` / `screener_master.inferred_sentiment`). Verified
2026-08-29: it returns the expected label for every name below, 0 mismatches.

It deliberately does NOT assert `NLPScreenerInference.domain_override`. That is an OVERRIDE
layer, not the classifier: its documented contract is to answer only for families the
generic layers get wrong and otherwise return None so the caller falls through to FinBERT
plus the generic keyword counts. Asserting a verdict from it for every name forced it to
answer for everything, which broke nine pre-existing tests in
`test_screener_sentiment_domain.py` -- including the MEASURED families, where a 5-year
backtest (oversold -1.25%/mo, t=-4.26, 0 of 6 years positive; overbought t=-0.18, no signal
either way) contradicts the plain-English reading.

RESOLVED 2026-12-13 (AF-20261213-04, which closes the oscillator part of AF-20260829-11): the two layers
used to disagree on oversold/overbought. The write path now follows the measured rule, after a
pre-registered replay read SHIP; test_oscillator_extremes_follow_the_measured_rule pins it.
"""
import unittest
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from nlp_engine import NLPScreenerInference
import screener_catalog_enricher as sce

class TestScreenerDomainClassification(unittest.TestCase):

    def test_bullish_classifications(self):
        bullish_names = [
            "15 min ROC Trending Up",
            "Annual Profit Growth higher than Industry Profit Growth",
            "Annual revenue and EPS positive surprise",
            "Broker Reco and Target Upgrades in the Past Six Months",
            "Bullish Harami Cross",
            "High Piotroski Score Screener",
            "Turnaround Companies: Loss to Profit QoQ",
            "Good Fundamental Stock Near 52 Week Low",
            "PE less than Industry PE",
            "PEG lower than Sector PEG"
        ]
        for name in bullish_names:
            sce_bias, _, _, _ = sce.resolve_screener_defaults('technical', 'neutral', name)
            self.assertEqual(sce_bias, 'bullish', f"SCE failed for {name}")

    def test_bearish_classifications(self):
        bearish_names = [
            "15 min ROC Trending Down",
            "15 min Williams %R crossed -80 from above",
            "15 min CCI Oversold",
            "15 min Willaims %R in Oversold zone",
            "Annual Profit Growth less than Industry Profit Growth",
            "Annual revenue and EPS negative surprise",
            "Broker downgrades in price or recommendation in the past one month",
            "CCI Trending Down",
            "CCI crossed below -100",
            "Companies with High Debt",
            "Profit to Loss Companies",
            "New 52 week low today"
        ]
        for name in bearish_names:
            sce_bias, _, _, _ = sce.resolve_screener_defaults('technical', 'neutral', name)
            self.assertEqual(sce_bias, 'bearish', f"SCE failed for {name}")

    def test_truly_neutral_classifications(self):
        neutral_names = [
            "15 min Williams %R in Overbought zone",
            "15 min ADX Mild Trending Stocks",
            "ADX Trending Stocks",
            "AI stocks in India",
            "Adani Group share prices & companies list",
            "ASM (Additional Surveillance Measure)/GSM (Graded Surveillance Measure) stock list"
        ]
        for name in neutral_names:
            override = NLPScreenerInference.domain_override(name)
            # Domain override returns None or neutral for generic thematic/ADX lists
            if override is not None:
                self.assertEqual(override, 'neutral', f"Failed for {name}")

    def test_oscillator_extremes_follow_the_measured_rule(self):
        """AF-20261213-04 (wired 2026-12-13, replay SHIP): oversold bearish, overbought neutral, on the
        write path AND domain_override. Replaces the AF-20260829-11 pin of their disagreement."""
        for name, want in (('15 min CCI Oversold', 'bearish'), ('15 min Williams %R in Overbought zone', 'neutral')):
            write_path, _, _, _ = sce.resolve_screener_defaults('technical', 'neutral', name)
            self.assertEqual(write_path, want)
            self.assertEqual(NLPScreenerInference.domain_override(name.lower()), want)

    def test_screener_defaults_preserves_existing_non_neutral_sentiment(self):
        bias, _, _, _ = sce.resolve_screener_defaults('other', 'bullish', 'Some Custom Screener')
        self.assertEqual(bias, 'bullish')

        bias_bearish, _, _, _ = sce.resolve_screener_defaults('other', 'bearish', 'Some Custom Screener')
        self.assertEqual(bias_bearish, 'bearish')

class MeasuredRedFlagScreenersStayBearish(unittest.TestCase):
    """AF-20261105-03: relabelling these two bullish removed the x0.5 red-flag veto, and the replay
    showed the vetoed names trailing their Hold cohort by -0.33%/day (t -2.91). They stay bearish
    until a new measurement says otherwise."""

    def test_low_debt_and_shrinking_losses_stay_bearish(self):
        from screener_catalog_enricher import classify_screener
        low_debt = ('18. Low Debt Stocks: Query: Identifies stocks from financially stable companies '
                    'with minimal debt levels, suitable for investors concerned about the risks '
                    'associated with high debt.')
        self.assertEqual(classify_screener(low_debt), 'bearish')
        self.assertEqual(classify_screener('Decreasing Quarterly LossesIdentify firms with improving '
                                           'financial performance'), 'bearish')

    def test_real_losses_stay_bearish(self):
        from screener_catalog_enricher import classify_screener
        self.assertEqual(classify_screener('Profit to Loss'), 'bearish')
        self.assertEqual(classify_screener('Increasing Quarterly Losses'), 'bearish')


if __name__ == '__main__':
    unittest.main()
