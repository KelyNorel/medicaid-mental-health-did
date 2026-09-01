"""
Pull state-year "Frequent Mental Distress" (FMD) prevalence from the CDC's
BRFSS Prevalence & Trends dataset (Socrata resource dttw-5yxu on data.cdc.gov),
and combine it with a hand-curated table of state Medicaid expansion status.

FMD is a standard public-health indicator: the share of adults reporting
14+ days in the past 30 days when their mental health was "not good"
(BRFSS "Healthy Days" module). It's the most commonly used outcome in the
Medicaid-expansion-and-mental-health literature, which is why it's used here.

Usage:
    python src/ingest.py

Output:
    data/processed/brfss_fmd_panel.csv  (state_abbr, year, fmd_pct, sample_size)

Note: data/processed/brfss_fmd_panel.csv is already committed to this repo
(pulled Sept 2026), so re-running this script is optional unless you want to
add more states or refresh to a later data vintage.
"""

import time
import requests
import pandas as pd

BASE_URL = "https://data.cdc.gov/resource/dttw-5yxu.json"

# Treatment states: Missouri and Oklahoma, both of which expanded Medicaid via
# voter-approved ballot measures effective July 2021.
# Control states: states that had not adopted ACA Medicaid expansion as of
# the end of the sample window (source: KFF "Status of State Medicaid
# Expansion Decisions", https://www.kff.org/medicaid/status-of-state-medicaid-expansion-decisions/).
STATES = ["MO", "OK", "AL", "FL", "GA", "KS", "MS", "SC", "TN", "TX", "WI", "WY"]

RESPONSE_LABEL = "14+ days when mental health not good"


def fetch_state(state_abbr: str) -> pd.DataFrame:
    """Fetch all 'Healthy Days' rows for one state and keep only the
    mental-health 14+ days response (i.e. Frequent Mental Distress)."""
    params = {
        "topic": "Healthy Days",
        "break_out": "Overall",
        "locationabbr": state_abbr,
        "$select": "year,response,data_value,sample_size",
        "$limit": 200,
    }
    resp = requests.get(BASE_URL, params=params, timeout=30)
    resp.raise_for_status()
    df = pd.DataFrame(resp.json())
    df = df[df["response"] == RESPONSE_LABEL].copy()
    df["state_abbr"] = state_abbr
    df["fmd_pct"] = pd.to_numeric(df["data_value"], errors="coerce")
    df["sample_size"] = pd.to_numeric(df["sample_size"], errors="coerce")
    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")
    return df[["state_abbr", "year", "fmd_pct", "sample_size"]]


def main():
    frames = []
    for state in STATES:
        print(f"Fetching {state}...")
        frames.append(fetch_state(state))
        time.sleep(0.5)  # polite pause between requests

    panel = pd.concat(frames, ignore_index=True)
    panel = panel.sort_values(["state_abbr", "year"]).reset_index(drop=True)

    out_path = "data/processed/brfss_fmd_panel.csv"
    panel.to_csv(out_path, index=False)
    print(f"Wrote {len(panel)} rows to {out_path}")


if __name__ == "__main__":
    main()
