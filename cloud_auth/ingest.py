from datetime import date, timedelta
import pandas as pd
from .config import STORE_DIR, USE_MOCK
from .credentials import get_aws
from .aws_billing import fetch_aws_billing
from .billing_mock import fetch_billing_mock

KEYS = ["date", "provider", "service", "region", "account_id"]

# Add a provider here once its real fetcher exists (Azure/GCP come later).
REAL_FETCHERS = {"AWS": fetch_aws_billing}
ENABLED_PROVIDERS = ["AWS", "Azure", "GCP"]


def billing_path(user):
    return STORE_DIR / f"billing_{user}.parquet"


def load_billing(user):
    p = billing_path(user)
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()


def _fetch(provider, user, start, end):
    if USE_MOCK:
        return fetch_billing_mock(provider, start, end)
    if provider not in REAL_FETCHERS:
        return pd.DataFrame()                  # real fetcher not built yet, skip
    creds = get_aws(user) if provider == "AWS" else None
    if creds is None:
        return pd.DataFrame()                  # user hasn't connected this provider
    return REAL_FETCHERS[provider](creds, start, end)


def ingest_billing(user, backfill_days=365, refresh_days=3):
    old = load_billing(user)
    if len(old):
        start = (old["date"].max().date() - timedelta(days=refresh_days)).isoformat()
    else:
        start = (date.today() - timedelta(days=backfill_days)).isoformat()
    end = (date.today() + timedelta(days=1)).isoformat()

    frames = [_fetch(p, user, start, end) for p in ENABLED_PROVIDERS]
    frames = [f for f in frames if len(f)]
    if not frames:
        return old

    merged = (pd.concat([old] + frames)
                .drop_duplicates(KEYS, keep="last")
                .sort_values("date")
                .reset_index(drop=True))
    merged.to_parquet(billing_path(user), index=False)
    return merged