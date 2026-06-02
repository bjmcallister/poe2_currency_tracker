"""
Analyzes currency price history and generates buy/hold/sell recommendations.
Uses linear regression slope and recent momentum to score each currency.
"""

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression


# ── Thresholds (tweak as needed) ──────────────────────────────────────────────
STRONG_BUY_SLOPE = 0.05     # > 5 % per interval
BUY_SLOPE = 0.01
SELL_SLOPE = -0.01
STRONG_SELL_SLOPE = -0.05

MOMENTUM_WEIGHT = 0.4       # weight of recent-vs-full momentum in final score
TREND_WEIGHT = 0.6


def _to_dataframe(history: list[dict]) -> pd.DataFrame:
    """Convert raw history list to a tidy DataFrame sorted by timestamp."""
    df = pd.DataFrame(history)
    if df.empty:
        return df

    # normalise common field names from the API
    for ts_col in ("Time", "timestamp", "date", "createdAt", "time"):
        if ts_col in df.columns:
            df["ts"] = pd.to_datetime(df[ts_col], utc=True, errors="coerce")
            break
    else:
        df["ts"] = pd.to_datetime(df.index, unit="s", utc=True)

    for price_col in ("Price", "chaosValue", "divineValue", "value", "price", "mean", "exaltedValue"):
        if price_col in df.columns:
            df["price"] = pd.to_numeric(df[price_col], errors="coerce")
            break

    df = df.dropna(subset=["ts", "price"]).sort_values("ts").reset_index(drop=True)
    return df


def _linear_slope(prices: np.ndarray) -> float:
    """Return the normalised linear-regression slope over the price series."""
    if len(prices) < 2:
        return 0.0
    x = np.arange(len(prices)).reshape(-1, 1)
    y = prices.reshape(-1, 1)
    model = LinearRegression().fit(x, y)
    slope = float(model.coef_[0][0])
    mean_price = float(np.mean(prices)) or 1.0
    return slope / mean_price  # normalise


def _momentum(prices: np.ndarray, recent_window: int = 3) -> float:
    """Compare mean of last N points to the overall mean."""
    if len(prices) < recent_window + 1:
        return 0.0
    recent = float(np.mean(prices[-recent_window:]))
    overall = float(np.mean(prices)) or 1.0
    return (recent - overall) / overall


def score_currency(history: list[dict]) -> dict:
    """
    Return a dict with keys:
        slope, momentum, score, recommendation, confidence
    """
    df = _to_dataframe(history)
    if df.empty or len(df) < 2:
        return {
            "slope": 0.0,
            "momentum": 0.0,
            "score": 0.0,
            "recommendation": "HOLD",
            "confidence": "Low",
        }

    prices = df["price"].values
    slope = _linear_slope(prices)
    mom = _momentum(prices)
    score = TREND_WEIGHT * slope + MOMENTUM_WEIGHT * mom

    if score >= STRONG_BUY_SLOPE:
        rec = "STRONG BUY"
        conf = "High"
    elif score >= BUY_SLOPE:
        rec = "BUY"
        conf = "Medium"
    elif score <= STRONG_SELL_SLOPE:
        rec = "STRONG SELL"
        conf = "High"
    elif score <= SELL_SLOPE:
        rec = "SELL"
        conf = "Medium"
    else:
        rec = "HOLD"
        conf = "Low"

    return {
        "slope": round(slope, 4),
        "momentum": round(mom, 4),
        "score": round(score, 4),
        "recommendation": rec,
        "confidence": conf,
    }


def analyze_all(
    currencies: list[dict],
    history_map: dict[str | int, list[dict]],
) -> pd.DataFrame:
    """
    Build a summary DataFrame for all currencies.

    Parameters
    ----------
    currencies   : flat list from fetcher.get_all_currencies()
    history_map  : {currency_id: history_list}
    """
    rows = []
    for item in currencies:
        cid = item.get("ApiId") or item.get("id") or item.get("name")
        # Use pre-fetched history or fall back to PriceLogs embedded in the item
        history = history_map.get(cid) or [
            l for l in item.get("PriceLogs", []) if l is not None
        ]
        analysis = score_currency(history)

        # Current price - API uses CurrentPrice in exalted orbs
        current_price = item.get("CurrentPrice")
        if current_price is None:
            for price_field in ("chaosValue", "divineValue", "value", "exaltedValue", "price"):
                if price_field in item and item[price_field] is not None:
                    current_price = item[price_field]
                    break

        # 7-day change: compare first and last PriceLogs if available
        logs = [l for l in item.get("PriceLogs", []) if l is not None]
        change_7d = None
        if len(logs) >= 2:
            first_price = logs[0].get("Price")
            last_price = logs[-1].get("Price")
            if first_price and last_price and first_price != 0:
                change_7d = round((last_price - first_price) / first_price * 100, 1)

        rows.append(
            {
                "id": cid,
                "name": item.get("Text") or item.get("name", "Unknown"),
                "category": item.get("category", ""),
                "current_price": current_price,
                "change_7d": change_7d,
                **analysis,
            }
        )

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("score", ascending=False).reset_index(drop=True)
    return df
