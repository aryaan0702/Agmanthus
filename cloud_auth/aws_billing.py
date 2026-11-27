import boto3
import pandas as pd
from .config import BILLING_COLS


def fetch_aws_billing(creds, start, end):
    """start/end are 'YYYY-MM-DD' strings. end is exclusive.
    Returns a daily dataframe of cost by service and region."""
    ce = boto3.client("ce", region_name="us-east-1",     # Cost Explorer only lives in us-east-1
                      aws_access_key_id=creds["access_key_id"],
                      aws_secret_access_key=creds["secret_access_key"])
    rows, token = [], None

    while True:
        params = dict(
            TimePeriod={"Start": start, "End": end},
            Granularity="DAILY",
            Metrics=["UnblendedCost", "NetUnblendedCost", "UsageQuantity"],
            GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"},
                     {"Type": "DIMENSION", "Key": "REGION"}],
        )
        if token:
            params["NextPageToken"] = token
        resp = ce.get_cost_and_usage(**params)

        for day in resp["ResultsByTime"]:
            for g in day["Groups"]:
                m = g["Metrics"]
                rows.append({
                    "date": day["TimePeriod"]["Start"],
                    "provider": "AWS",
                    "service": g["Keys"][0],
                    "region": g["Keys"][1],
                    "usage_quantity": float(m["UsageQuantity"]["Amount"]),
                    "unblended_cost": float(m["UnblendedCost"]["Amount"]),
                    "net_cost": float(m["NetUnblendedCost"]["Amount"]),
                    "currency": m["UnblendedCost"]["Unit"],
                    "account_id": creds["account_id"],
                })
        token = resp.get("NextPageToken")
        if not token:
            break

    df = pd.DataFrame(rows, columns=BILLING_COLS)
    df["date"] = pd.to_datetime(df["date"])
    return df