from cloud_auth.ingest import ingest_billing

df = ingest_billing("aryan", backfill_days=1500)   # mock data spans about 3 years
print(df.tail())
print("Rows:", len(df), "| Total cost:", df["unblended_cost"].sum())