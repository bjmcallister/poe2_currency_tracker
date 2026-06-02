# POE2 Currency Tracker

A Python/Streamlit dashboard that fetches Path of Exile 2 currency prices from [poe2scout.com](https://poe2scout.com), graphs them over time, and provides **buy / hold / sell recommendations** based on trend analysis.

## Features
- 📡 Live data from the POE2 Scout API (current league auto-detected)
- 📊 Overview table with colour-coded recommendations
- 🔍 Per-currency price history chart with trend line
- 📈 Score vs 7-day change scatter plot
- 💾 5-minute local JSON cache to avoid hammering the API

## Recommendations
| Signal | Meaning |
|--------|---------|
| **STRONG BUY** | Sharp upward trend + positive momentum |
| **BUY** | Moderate upward trend |
| **HOLD** | Relatively flat price action |
| **SELL** | Moderate downward trend |
| **STRONG SELL** | Sharp downward trend + negative momentum |

## Setup

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Project Structure
```
app.py             – Streamlit entry point
src/
  fetcher.py       – API + caching layer
  analyzer.py      – Trend scoring & recommendations
  grapher.py       – Plotly chart builders
data/              – Auto-created cache directory
requirements.txt
```
