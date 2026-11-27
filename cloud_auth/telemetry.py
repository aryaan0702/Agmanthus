import joblib
import pandas as pd
from .config import ROOT, STORE_DIR, USE_MOCK

MODEL_PATH = ROOT / "backend" / "models" / "cloud_server_isolation_forest_pipeline.joblib"
MOCK_CSV = ROOT / "data" / "synthetic_cloud_server_utilisation_50000.csv"

FEATURES = ["cpu_util_pct", "ram_util_pct", "disk_util_pct", "network_in_mb",
            "network_out_mb", "request_count", "cpu_rolling_mean", "ram_rolling_mean"]
KEYS = ["timestamp", "server_id"]


def telemetry_path(user):
    return STORE_DIR / f"telemetry_{user}.parquet"


def scored_path(user):
    return STORE_DIR / f"telemetry_scored_{user}.parquet"


def fetch_telemetry_mock():
    """Later: replace with CloudWatch fetch that returns the same columns."""
    df = pd.read_csv(MOCK_CSV)
    return df.drop(columns=["is_anomaly", "cpu_rolling_mean", "ram_rolling_mean"], errors="ignore")


def normalize(df):
    """Validate + clean + add rolling features (window=12, same as training)."""
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    for c in FEATURES[:6]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = (df.dropna(subset=["server_id", "timestamp"])
            .drop_duplicates(KEYS)
            .sort_values(["server_id", "timestamp"]))
    g = df.groupby("server_id")
    df["cpu_rolling_mean"] = g["cpu_util_pct"].transform(lambda s: s.rolling(12, min_periods=1).mean())
    df["ram_rolling_mean"] = g["ram_util_pct"].transform(lambda s: s.rolling(12, min_periods=1).mean())
    return df.reset_index(drop=True)


def score(df):
    model = joblib.load(MODEL_PATH)
    X = df[FEATURES]
    out = df.copy()
    out["predicted_anomaly"] = (model.predict(X) == -1).astype(int)
    out["anomaly_score"] = -model.decision_function(X)
    # simple explanation: which feature is furthest from that server's own normal
    z = (X - X.groupby(df["server_id"]).transform("mean")) / (X.groupby(df["server_id"]).transform("std") + 1e-9)
    out["main_reason"] = z.abs().idxmax(axis=1)
    return out


def run_telemetry_pipeline(user):
    """fetch -> validate/normalize -> store -> score -> store scored."""
    raw = fetch_telemetry_mock() if USE_MOCK else None
    if raw is None:
        raise NotImplementedError("Real CloudWatch fetch comes later. Keep USE_MOCK = True.")
    clean = normalize(raw)
    clean.to_parquet(telemetry_path(user), index=False)
    scored = score(clean)
    scored.to_parquet(scored_path(user), index=False)
    return scored


def load_scored(user):
    p = scored_path(user)
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()