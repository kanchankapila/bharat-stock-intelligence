from screener_reference import canonical_horizon, load_reference, review_horizon, CANONICAL_HORIZONS


def test_legacy_horizons_map_to_the_canonical_vocabulary():
    assert canonical_horizon('medium_term') == 'positional'
    assert canonical_horizon('short_term') == 'swing'
    assert canonical_horizon('intraday') == 'intraday'


def test_single_session_events_are_intraday_whatever_the_catalog_says():
    assert review_horizon('New 52 week high today', 'swing')[0] == 'intraday'
    assert review_horizon('NSE Stocks at Upper Circuit', 'swing')[0] == 'intraday'
    assert review_horizon('Low PE Stocks', 'medium_term')[0] == 'positional'


def test_reference_file_uses_only_canonical_horizons_and_keeps_scoring_bias_unchanged():
    ref = load_reference()
    assert ref
    for row in ref.values():
        assert row['reviewed_horizon'] in CANONICAL_HORIZONS
        assert row['scoring_bias'] == row['live_bias']


def _row(**kw):
    base = {'live_bias': 'bearish', 'reviewed_bias': 'bullish', 'status': 'horizon_unreviewed',
            'live_horizon': 'swing', 'reviewed_horizon': 'swing', 'category': 'valuation'}
    return {**base, **kw}


def test_bias_override_flips_non_intraday_and_never_touches_intraday():
    from screener_reference import bias_override
    assert bias_override(_row()) == 'bullish'
    assert bias_override(_row(live_horizon='intraday', reviewed_horizon='intraday')) is None
    assert bias_override(_row(reviewed_horizon='intraday')) is None


def test_bias_override_leaves_indicator_conventions_and_risk_vetoes_alone():
    from screener_reference import bias_override
    assert bias_override(_row(category='technical', live_bias='bullish', reviewed_bias='neutral')) is None
    assert bias_override(_row(category='technical', live_bias='bullish', reviewed_bias='bearish')) == 'bearish'
    assert bias_override(_row(category='risk_red_flags', live_bias='bearish', reviewed_bias='neutral')) is None
    assert bias_override(_row(status='bias_unreviewed')) is None


def test_lapsed_symbols_withdraws_only_on_healthy_run():
    from screener_reference import lapsed_symbols
    stored = {f"S{i}" for i in range(20)}
    assert lapsed_symbols(stored, stored - {"S0", "S1"}) == {"S0", "S1"}
    assert lapsed_symbols(stored, {"S0", "S1"}) == set()
    assert lapsed_symbols({"A", "B"}, {"A"}) == {"B"}
