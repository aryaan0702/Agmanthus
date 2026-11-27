import pandas as pd
from .config import ROOT, BILLING_COLS

CSV_PATH = ROOT / "data" / "cloud_billing_3yr.csv"


def fetch_billing_mock(provider, start, end):
    """Same output format as the real fetchers, for any provider, from your local CSV."""
    df = pd.read_csv(CSV_PATH, parse_dates=["date"])
    df = df[(df["provider"] == provider)
            & (df["date"] >= start) & (df["date"] < end)]

    out = (df.groupby(["date", "provider", "service", "region", "account_id"], as_index=False)
             .agg(usage_quantity=("usage_quantity", "sum"),
                  unblended_cost=("gross_cost_usd", "sum"),
                  net_cost=("net_cost_usd", "sum")))
    out["currency"] = "USD"
    return out[BILLING_COLS]