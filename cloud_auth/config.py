from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORE_DIR = ROOT / ".cloud_store"   # encrypted credentials and downloaded data go here
STORE_DIR.mkdir(exist_ok=True)

BILLING_COLS = ["date", "provider", "service", "region", "usage_quantity",
                "unblended_cost", "net_cost", "currency", "account_id"]

USE_MOCK = True     # set to False when you have real AWS keys