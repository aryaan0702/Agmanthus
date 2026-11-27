import streamlit as st
import pandas as pd
import plotly.express as px

from cloud_auth.ingest import ingest_billing, load_billing
from modules.anomaly_function_streamlit import render_anomaly_detection

USER = "aryan"

# Page configuration
st.set_page_config(
    page_title="Agmanthus | Cloud Cost Dashboard",
    page_icon="☁️",
    layout="wide"
)


# Load dataset
@st.cache_data(ttl=3600)
def load_data():
    df = load_billing(USER)
    if df.empty:
        return df
    df = df.rename(columns={"unblended_cost": "cost"})
    df["date"] = pd.to_datetime(df["date"])
    return df


# Dashboard title
st.title("☁️ Agmanthus")
st.subheader("Multi-Cloud Cost Management Dashboard")
st.caption("Monitor and analyze Clouds spending.")

# Sidebar: sync button
st.sidebar.header("Data")
if st.sidebar.button("🔄 Sync billing data"):
    with st.spinner("Fetching billing data..."):
        ingest_billing(USER, backfill_days=1500)   # use 365 for real AWS
    st.cache_data.clear()
    st.rerun()

df = load_data()
if df.empty:
    st.info("No billing data yet. Click 'Sync billing data' in the sidebar.")
    st.stop()

# Sidebar filters
st.sidebar.header("Filters")

start_date = st.sidebar.date_input(
    "Start Date",
    value=df["date"].min().date(),
    min_value=df["date"].min().date(),
    max_value=df["date"].max().date()
)

end_date = st.sidebar.date_input(
    "End Date",
    value=df["date"].max().date(),
    min_value=df["date"].min().date(),
    max_value=df["date"].max().date()
)

providers = st.sidebar.multiselect(
    "Cloud Provider",
    options=sorted(df["provider"].unique()),
    default=sorted(df["provider"].unique())
)

services = st.sidebar.multiselect(
    "Service",
    options=sorted(df["service"].unique()),
    default=sorted(df["service"].unique())
)

filtered_df = df[
    df["provider"].isin(providers)
    & df["service"].isin(services)
    & (df["date"].dt.date >= start_date)
    & (df["date"].dt.date <= end_date)
].copy()

if filtered_df.empty:
    st.warning("No billing records found. Please select at least one cloud provider and service.")
    st.stop()

# KPI calculations
total_cost = filtered_df["cost"].sum()
provider_cost = filtered_df.groupby("provider")["cost"].sum()
service_cost = filtered_df.groupby("service")["cost"].sum()

most_expensive_provider = provider_cost.idxmax()
most_expensive_service = service_cost.idxmax()

daily_cost = filtered_df.groupby("date")["cost"].sum().sort_index()
daily_average = daily_cost.mean()

daily_change = None
if len(daily_cost) >= 2:
    previous_day_cost = daily_cost.iloc[-2]
    latest_day_cost = daily_cost.iloc[-1]
    if previous_day_cost != 0:
        daily_change = (latest_day_cost - previous_day_cost) / previous_day_cost * 100

# KPI cards
c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Cloud Cost", f"${total_cost:,.0f}")
c2.metric("Highest-Cost Provider", most_expensive_provider)
c3.metric("Highest-Cost Service", most_expensive_service)
c4.metric(
    "Average Daily Cost",
    f"${daily_average:,.0f}",
    delta=f"{daily_change:+.1f}% vs previous day" if daily_change is not None else None,
    delta_color="inverse"
)

st.divider()

# Provider-wise and service-wise cost
left, right = st.columns(2)

with left:
    st.subheader("Cost by Cloud Provider")
    provider_chart = filtered_df.groupby("provider", as_index=False)["cost"].sum()

    fig = px.bar(
        provider_chart,
        x="provider",
        y="cost",
        color="provider",
        title="Total Spending by Provider",
        labels={"provider": "Cloud Provider", "cost": "Total Cost ($)"},
        template="plotly_white"
    )
    fig.update_traces(texttemplate="$%{y:,.0f}", textposition="outside")
    fig.update_layout(showlegend=False, yaxis_title="Cost ($)", xaxis_title="Cloud Provider")
    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("Cost by Service")
    service_chart = filtered_df.groupby("service", as_index=False)["cost"].sum()

    fig = px.pie(
        service_chart,
        names="service",
        values="cost",
        title="Spending Distribution by Service",
        hole=0.4,
        template="plotly_white"
    )
    fig.update_traces(
        textinfo="label+percent",
        hovertemplate="<b>%{label}</b><br>Cost: $%{value:,.0f}<br>Share: %{percent}<extra></extra>"
    )
    st.plotly_chart(fig, use_container_width=True)

# Daily cost trend
st.subheader("Daily Cloud Spending Trend")

daily_trend = filtered_df.groupby("date", as_index=False)["cost"].sum()

fig = px.line(
    daily_trend,
    x="date",
    y="cost",
    title="Daily Total Cloud Cost",
    labels={"date": "Date", "cost": "Total Cost ($)"},
    template="plotly_white"
)
fig.update_traces(
    line=dict(width=3),
    hovertemplate="Date: %{x|%d %b %Y}<br>Total Cost: $%{y:,.0f}<extra></extra>"
)
fig.update_layout(xaxis_title="Date", yaxis_title="Cost ($)", hovermode="x unified")
st.plotly_chart(fig, use_container_width=True)

# Cloud Cost Breakdown
st.subheader("Cloud Cost Breakdown")

granularity = st.selectbox("Group spending by", ["Auto", "Daily", "Monthly", "Quarterly"], index=0)

selected_days = (end_date - start_date).days + 1

if granularity == "Auto":
    if selected_days <= 31:
        selected_granularity = "Daily"
    elif selected_days <= 365:
        selected_granularity = "Monthly"
    else:
        selected_granularity = "Quarterly"
else:
    selected_granularity = granularity

if selected_granularity == "Daily":
    periods = filtered_df["date"].dt.to_period("D")
elif selected_granularity == "Monthly":
    periods = filtered_df["date"].dt.to_period("M")
else:
    periods = filtered_df["date"].dt.to_period("Q")

breakdown = (
    filtered_df.assign(Period=periods.astype(str))
    .groupby("Period", as_index=False)
    .agg(
        Total_Cost=("cost", "sum"),
        Services_Used=("service", "nunique"),
        Providers_Used=("provider", "nunique")
    )
    .sort_values("Period")
    .reset_index(drop=True)
)
breakdown["Total_Cost"] = breakdown["Total_Cost"].map(lambda c: f"${c:,.0f}")

st.caption(f"Showing {selected_granularity.lower()} spending.")
st.dataframe(breakdown, use_container_width=True, hide_index=True)

# Top 5 Most Expensive Services by Region
st.subheader("Top 5 Most Expensive Services by Region")

top_cost = (
    filtered_df.groupby(["service", "region"], as_index=False)["cost"]
    .sum()
    .sort_values("cost", ascending=False)
    .head(5)
)
top_cost["cost"] = top_cost["cost"].map(lambda c: f"${c:,.0f}")
st.dataframe(top_cost, use_container_width=True, hide_index=True)

# Export filtered billing data
st.subheader("Export Data")

csv_data = filtered_df.to_csv(index=False).encode("utf-8")
st.download_button(
    label="Download Billing Records (CSV)",
    data=csv_data,
    file_name="agmanthus_billing_records.csv",
    mime="text/csv"
)

# Anomaly detection (model path is still hardcoded; fixed in the telemetry step)
try:
    render_anomaly_detection(USER)
except Exception as e:
    st.warning(f"Anomaly detection unavailable: {e}")