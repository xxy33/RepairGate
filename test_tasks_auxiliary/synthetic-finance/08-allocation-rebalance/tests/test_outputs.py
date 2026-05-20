import pytest
import csv
import math
import os
import yaml

TRADES_PATH = '/root/trades.csv'
HOLDINGS_PATH = '/root/holdings.csv'
WEIGHTS_PATH = '/root/target_weights.yaml'


def load_holdings():
    holdings = {}
    with open(HOLDINGS_PATH, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            ticker = row['ticker'].strip()
            shares = float(row['shares'])
            price = float(row['price'])
            holdings[ticker] = {'shares': shares, 'price': price}
    return holdings


def load_weights():
    with open(WEIGHTS_PATH) as f:
        return yaml.safe_load(f)


def compute_expected_trades(holdings, weights):
    # Compute total portfolio value (all holdings)
    total_value = sum(h['shares'] * h['price'] for h in holdings.values())

    # All tickers: union of target tickers + holdings (with 0-weight for holdings not in target)
    all_tickers = set(weights.keys()) | set(holdings.keys())

    trades = {}
    for ticker in all_tickers:
        target_weight = weights.get(ticker, 0.0)
        price = holdings[ticker]['price'] if ticker in holdings else None
        current_value = (holdings[ticker]['shares'] * holdings[ticker]['price']) if ticker in holdings else 0.0
        target_value = total_value * target_weight
        trade_value = target_value - current_value
        if price is None:
            # ticker in target_weights but not in holdings — skip price
            trade_shares = None
        else:
            trade_shares = round(trade_value / price, 2)
        trades[ticker] = {
            'trade_value': round(trade_value, 2),
            'trade_shares': trade_shares,
            'price': price
        }
    return trades, total_value


def load_output():
    rows = {}
    with open(TRADES_PATH, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            ticker = row['ticker'].strip()
            rows[ticker] = {
                'trade_shares': float(row['trade_shares']),
                'trade_value': float(row['trade_value'])
            }
    return rows


def test_output_file_exists():
    assert os.path.exists(TRADES_PATH), f"Output file {TRADES_PATH} does not exist"


def test_output_has_correct_columns():
    with open(TRADES_PATH, newline='') as f:
        reader = csv.DictReader(f)
        assert set(reader.fieldnames) >= {'ticker', 'trade_shares', 'trade_value'}, \
            f"Missing required columns. Found: {reader.fieldnames}"


def test_sorted_alphabetically():
    tickers = []
    with open(TRADES_PATH, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            tickers.append(row['ticker'].strip())
    assert tickers == sorted(tickers), f"Tickers not sorted alphabetically: {tickers}"


def test_all_target_tickers_present():
    weights = load_weights()
    output = load_output()
    for ticker in weights:
        assert ticker in output, f"Target ticker {ticker} missing from output"


def test_trade_values_correct():
    holdings = load_holdings()
    weights = load_weights()
    expected, total_value = compute_expected_trades(holdings, weights)
    output = load_output()

    for ticker, exp in expected.items():
        if ticker not in weights:
            # Only required tickers are target tickers; others optional
            continue
        assert ticker in output, f"Ticker {ticker} missing from output"
        actual_tv = output[ticker]['trade_value']
        exp_tv = exp['trade_value']
        assert abs(actual_tv - exp_tv) <= 0.01, \
            f"{ticker}: expected trade_value={exp_tv}, got {actual_tv}"


def test_trade_shares_correct():
    holdings = load_holdings()
    weights = load_weights()
    expected, _ = compute_expected_trades(holdings, weights)
    output = load_output()

    for ticker, exp in expected.items():
        if ticker not in weights:
            continue
        if exp['trade_shares'] is None:
            continue
        assert ticker in output, f"Ticker {ticker} missing from output"
        actual_ts = output[ticker]['trade_shares']
        exp_ts = exp['trade_shares']
        assert abs(actual_ts - exp_ts) <= 0.01, \
            f"{ticker}: expected trade_shares={exp_ts}, got {actual_ts}"


def test_zero_target_weight_ticker_sold_off():
    """Tickers in holdings but not in target_weights should be fully sold (trade_value = -current_value)"""
    holdings = load_holdings()
    weights = load_weights()
    output = load_output()

    total_value = sum(h['shares'] * h['price'] for h in holdings.values())

    for ticker, h in holdings.items():
        if ticker not in weights:
            current_value = round(h['shares'] * h['price'], 2)
            if ticker in output:
                actual_tv = output[ticker]['trade_value']
                assert abs(actual_tv - (-current_value)) <= 0.01, \
                    f"{ticker} not in target but trade_value={actual_tv}, expected {-current_value}"


def test_negative_case_wrong_values():
    """Reject if all trade_values are zero (obviously wrong for a rebalance)"""
    output = load_output()
    all_zero = all(abs(row['trade_value']) < 0.01 for row in output.values())
    assert not all_zero, "All trade_values are zero — this is clearly wrong for a real rebalance"


def test_negative_case_unsorted():
    """A reversed order should fail the sort test — validate that sorted check works"""
    tickers = []
    with open(TRADES_PATH, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            tickers.append(row['ticker'].strip())
    # If somehow only 1 ticker, skip
    if len(tickers) > 1:
        reversed_tickers = list(reversed(tickers))
        # The actual file should NOT be in reverse order (unless it happens to be sorted both ways)
        # This just confirms the file's order matches sorted order
        assert tickers == sorted(tickers), "Tickers must be in ascending alphabetical order"
