# POE2 Currency Tracker - Copilot Instructions

## Project Overview
A Python-based tool to fetch Path of Exile 2 currency prices, graph them over time, and recommend buy/hold/sell actions based on price trends.

## Tech Stack
- **Python 3.12+**
- **Streamlit** – interactive dashboard UI
- **Pandas** – data manipulation
- **Plotly** – interactive charts
- **Requests** – API calls
- **scikit-learn / numpy** – trend analysis for recommendations

## Project Structure
- `app.py` – Streamlit dashboard entry point
- `src/fetcher.py` – Fetches currency data from POE2 APIs
- `src/analyzer.py` – Analyzes price trends and generates recommendations
- `src/grapher.py` – Builds Plotly charts
- `data/` – Cached JSON data from API responses
- `requirements.txt` – Python dependencies

## API Notes
- Primary: `https://poe2scout.com/api/` or `https://poe.ninja/api/data/`
- League name must match current active league

## Running
```bash
pip install -r requirements.txt
streamlit run app.py
```
