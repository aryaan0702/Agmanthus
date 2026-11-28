import streamlit as st
import plotly.express as px
import sklearn

print("SCIKIT-LEARN VERSION:", sklearn.__version__)

from cloud_auth.telemetry import load_scored, run_telemetry_pipeline


def render_anomaly_detection(user):
    st.divider()
    st.title("🤖 AI Server Anomaly Detection")
    st.caption("Runs automatically on telemetry pulled by the pipeline (Isolation Forest).")

    if st.button("🔄 Sync telemetry & detect anomalies"):
        with st.spinner("Fetching telemetry and scoring..."):
            run_telemetry_pipeline(user)
        st.rerun()

    results = load_scored(user)
    if results.empty:
        st.info("No telemetry yet. Click 'Sync telemetry & detect anomalies'.")
        return

    # Summary
    total = len(results)
    n_anom = int(results["predicted_anomaly"].sum())
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Records Analyzed", f"{total:,}")
    c2.metric("Anomalies Detected", f"{n_anom:,}")
    c3.metric("Servers Affected", results.loc[results.predicted_anomaly == 1, "server_id"].nunique())
    c4.metric("Anomaly Rate", f"{n_anom / total * 100:.2f}%")

    # Top anomalous servers
    anomalies = results[results.predicted_anomaly == 1]
    if anomalies.empty:
        st.success("No anomalies detected.")
        return

    st.subheader("Servers with most anomalies")
    by_server = (anomalies.groupby("server_id").size()
                 .sort_values(ascending=False).head(10).rename("anomalies").reset_index())
    st.dataframe(by_server, use_container_width=True, hide_index=True)

    # Per-server drill-down
    st.subheader("Server drill-down")
    server = st.selectbox("Select server", by_server["server_id"].tolist())
    metric = st.selectbox("Metric", ["cpu_util_pct", "ram_util_pct", "disk_util_pct",
                                     "network_in_mb", "network_out_mb", "request_count"])
    sdf = results[results.server_id == server].copy()
    sdf["status"] = sdf["predicted_anomaly"].map({0: "Normal", 1: "Anomaly"})
    fig = px.scatter(sdf, x="timestamp", y=metric, color="status",
                     color_discrete_map={"Normal": "#9ca3af", "Anomaly": "#dc2626"},
                     hover_data=["anomaly_score", "main_reason"], template="plotly_white",
                     title=f"{metric} for {server}")
    st.plotly_chart(fig, use_container_width=True)

    # Details + export
    st.subheader("Detected anomalies (worst first)")
    cols = ["timestamp", "server_id", "anomaly_score", "main_reason",
            "cpu_util_pct", "ram_util_pct", "disk_util_pct"]
    show = anomalies.sort_values("anomaly_score", ascending=False)[cols]
    st.dataframe(show.head(500), use_container_width=True, hide_index=True)
    st.download_button("Download anomalies (CSV)", show.to_csv(index=False).encode("utf-8"),
                       file_name="server_anomalies.csv", mime="text/csv")