"""
Fetches currency data from the POE2 Scout API.
API docs: https://poe2scout.com/api/swagger
"""

import re
import json
import time
import requests
from pathlib import Path

BASE_URL = "https://poe2scout.com/api"
REALM = "poe2"
CACHE_DIR = Path(__file__).parent.parent / "data"
CACHE_TTL = 300  # seconds (5 minutes)

KNOWN_CATEGORIES = [
    "currency", "ultimatum", "delirium", "breach", "expedition", "ritual",
]


def _cache_path(name: str) -> Path:
    CACHE_DIR.mkdir(exist_ok=True)
    return CACHE_DIR / f"{name}.json"


def _safe_key(key: str) -> str:
    return re.sub(r'[^\w\-]', '_', key)[:120]


def _load_cache(name: str) -> dict | None:
    p = _cache_path(name)
    if p.exists():
        data = json.loads(p.read_text())
        if time.time() - data.get("_cached_at", 0) < CACHE_TTL:
            return data
    return None


def _save_cache(name: str, data: dict) -> None:
    data["_cached_at"] = time.time()
    _cache_path(name).write_text(json.dumps(data))


def _league_short(league: dict | str) -> str:
    """Return the ShortName used in API URLs."""
    if isinstance(league, str):
        return league
    return league.get("ShortName") or league.get("Value") or str(league)


def _league_display(league: dict | str) -> str:
    """Return the human-readable league name."""
    if isinstance(league, str):
        return league
    return league.get("Value") or league.get("ShortName") or str(league)


def get_leagues() -> list[dict]:
    """Return list of available leagues."""
    cached = _load_cache("leagues")
    if cached:
        return cached["leagues"]
    resp = requests.get(f"{BASE_URL}/{REALM}/Leagues", timeout=10)
    resp.raise_for_status()
    leagues = resp.json()
    _save_cache("leagues", {"leagues": leagues})
    return leagues


def get_current_league() -> dict:
    """Return the league object for the current active league."""
    leagues = get_leagues()
    # Prefer IsCurrent=True non-HC
    for league in leagues:
        if league.get("IsCurrent") and "hc" not in league.get("ShortName", "").lower():
            return league
    # Fallback: first IsCurrent
    for league in leagues:
        if league.get("IsCurrent"):
            return league
    return leagues[0]


def get_currencies_by_category(league_short: str, category: str, page: int = 1, page_size: int = 100) -> dict:
    """Return one page of currencies for a category."""
    key = _safe_key(f"cat_{league_short}_{category}_p{page}")
    cached = _load_cache(key)
    if cached:
        return cached["data"]
    url = f"{BASE_URL}/{REALM}/Leagues/{league_short}/Currencies/ByCategory"
    resp = requests.get(url, params={"Category": category, "Page": page, "PageSize": page_size}, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    _save_cache(key, {"data": data})
    return data


def get_all_currencies(league_short: str) -> list[dict]:
    """Return flat list of all currency items across all known categories."""
    all_items = []
    for cat in KNOWN_CATEGORIES:
        page = 1
        while True:
            try:
                data = get_currencies_by_category(league_short, cat, page=page)
            except Exception:
                break
            items = data.get("Items", [])
            for item in items:
                item["category"] = cat
            all_items.extend(items)
            if page >= data.get("Pages", 1):
                break
            page += 1
    return all_items


def get_currency_price_history(league_short: str, currency_api_id: str, days: int = 7) -> list[dict]:
    """
    Return price history for a currency.
    The API embeds PriceLogs in the ByCategory response; this function fetches
    the single-currency endpoint and returns its PriceLogs.
    """
    key = _safe_key(f"hist_{league_short}_{currency_api_id}")
    cached = _load_cache(key)
    if cached:
        return cached["history"]
    url = f"{BASE_URL}/{REALM}/Leagues/{league_short}/Currencies/{currency_api_id}"
    resp = requests.get(url, timeout=10)
    if resp.status_code != 200:
        return []
    data = resp.json()
    logs = [l for l in data.get("PriceLogs", []) if l is not None]
    _save_cache(key, {"history": logs})
    return logs


def clear_cache() -> None:
    """Delete all cached data files."""
    for f in CACHE_DIR.glob("*.json"):
        f.unlink()
