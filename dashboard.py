import os
import glob
import subprocess
import sys
import time
import altair as alt
import pandas as pd
import streamlit as st
import config

st.set_page_config(
    page_title="Edge DMS Live Telemetry",
    layout="wide",
    initial_sidebar_state="collapsed"
)

os.makedirs(config.EXPORT_DIR, exist_ok=True)

# Persist active driver details across reruns
if "active_driver_name" not in st.session_state:
    st.session_state.active_driver_name = ""
if "active_driver_license" not in st.session_state:
    st.session_state.active_driver_license = ""
if "nav_section" not in st.session_state:
    st.session_state.nav_section = "Start Live DMS"

def get_valid_sessions():
    files = sorted(glob.glob(os.path.join(config.EXPORT_DIR, "dms_session_*.csv")), reverse=True)
    valid = []
    for f in files:
        try:
            if os.path.getsize(f) > 250:  # Skip empty/aborted 0-second files
                valid.append(f)
        except OSError:
            continue
    return valid

session_files = get_valid_sessions()

# --- SLIDE-OUT MENU (Top-Left > / ☰) ---
with st.sidebar:
    st.title("Edge DMS Menu")
    nav_options = [
        "Start Live DMS",
        "Telemetry & Live Graphs",
        "Fleet Directory",
        "Alert Event Log"
    ]
    section = st.radio(
        "Navigate Sections:",
        nav_options,
        index=nav_options.index(st.session_state.nav_section)
    )
    st.session_state.nav_section = section

    st.divider()
    live_stream = st.toggle("Live Stream Mode (1.5s)", value=True)
    if st.button("Refresh Now", use_container_width=True):
        st.rerun()

    st.divider()
    if session_files:
        if live_stream:
            selected_file = session_files[0]
            st.caption(f"Streaming: `{os.path.basename(selected_file)}`")
        else:
            selected_file = st.selectbox(
                "Select Session CSV:",
                session_files,
                format_func=lambda p: os.path.basename(p)
            )
    else:
        selected_file = None
        st.caption("No recorded sessions yet.")

def load_active_df(filepath):
    if not filepath or not os.path.exists(filepath):
        return None
    try:
        df = pd.read_csv(filepath)
        return df if not df.empty else None
    except Exception:
        return None

def plot_live_metric(dataframe, col_name, label, normal_color, avg_val, y_max=None):
    y_scale = alt.Scale(domain=[0, y_max]) if y_max else alt.Undefined
    fmt = ".3f" if avg_val < 1 else ".1f"

    nearest = alt.selection_point(nearest=True, on="pointerover", fields=["Sec"], empty=False)
    base = alt.Chart(dataframe).encode(x=alt.X("Sec:Q", title="Time (Seconds)"))

    line = base.mark_line(color=normal_color, strokeWidth=2.3).encode(
        y=alt.Y(f"{col_name}:Q", title=label, scale=y_scale)
    )

    points = base.mark_circle(color="#FFFFFF", size=65).encode(
        y=f"{col_name}:Q",
        opacity=alt.condition(nearest, alt.value(1), alt.value(0)),
        tooltip=[
            alt.Tooltip("Sec:Q", title="Time (s)"),
            alt.Tooltip(f"{col_name}:Q", title=label, format=fmt)
        ]
    )

    crosshair = base.mark_rule(color="#888888", strokeDash=[3, 3]).encode(
        opacity=alt.condition(nearest, alt.value(0.8), alt.value(0))
    ).add_params(nearest)

    avg_df = pd.DataFrame({"AvgValue": [avg_val]})
    avg_line = alt.Chart(avg_df).mark_rule(
        color="#FF4B4B", strokeDash=[6, 4], strokeWidth=2
    ).encode(y="AvgValue:Q")

    avg_text = alt.Chart(avg_df).mark_text(
        align="left", baseline="bottom", dx=6, dy=-4,
        color="#FF4B4B", fontWeight="bold"
    ).encode(
        x=alt.value(0),
        y="AvgValue:Q",
        text=alt.value(f"Avg: {avg_val:{fmt}}")
    )

    return (line + crosshair + points + avg_line + avg_text).properties(height=235).interactive()

# --- HEADER ---
hdr_left, hdr_right = st.columns([3, 1])
with hdr_left:
    st.title("Edge DMS Live Telemetry Console")
with hdr_right:
    if live_stream:
        st.success("LIVE STREAMING: ON")
    else:
        st.info("LIVE STREAMING: PAUSED")

# SECTION 1: START LIVE DMS (Requires Real Driver Name & License)
if section == "Start Live DMS":
    st.subheader("Driver Registration & Session Launch")
    with st.form("driver_launch_form"):
        col1, col2 = st.columns(2)
        with col1:
            driver_name = st.text_input(
                "Driver Name *",
                value=st.session_state.active_driver_name,
                placeholder="Enter driver full name (required)"
            )
        with col2:
            driver_license = st.text_input(
                "Driver License / ID *",
                value=st.session_state.active_driver_license,
                placeholder="e.g., TN-38-20260014 (required)"
            )

        submitted = st.form_submit_button("Start Live DMS Camera", type="primary")
        if submitted:
            name_val = driver_name.strip()
            lic_val = driver_license.strip()
            if not name_val or not lic_val:
                st.error("Please enter both **Driver Name** and **Driver License / ID** before starting.")
            else:
                st.session_state.active_driver_name = name_val
                st.session_state.active_driver_license = lic_val
                subprocess.Popen([sys.executable, "main.py", name_val, lic_val])
                st.session_state.nav_section = "Telemetry & Live Graphs"
                time.sleep(1.2)  # Wait for initial CSV header creation
                st.rerun()

# SECTION 2: TELEMETRY & LIVE GRAPHS
elif section == "Telemetry & Live Graphs":
    df = load_active_df(selected_file)
    if df is None:
        st.info("Waiting for live telemetry... Go to **Start Live DMS** in the top-left menu to begin.")
    else:
        d_name = df["DriverName"].iloc[0] if "DriverName" in df.columns else "Unknown"
        d_lic = df["DriverLicense"].iloc[0] if "DriverLicense" in df.columns else "N/A"
        latest_state = df["State"].iloc[-1]
        latest_score = df["RiskScore"].iloc[-1]

        info_col, window_col = st.columns([2, 2])
        with info_col:
            st.markdown(f"**Driver:** {d_name} &nbsp;|&nbsp; **License:** `{d_lic}` &nbsp;|&nbsp; **State:** `{latest_state}` ({latest_score:.0f}/100)")
        with window_col:
            window_mode = st.radio(
                "View Window:",
                ["Last 60 Seconds (Live Window)", "Full Session"],
                horizontal=True
            )

        plot_df = df.copy()
        if window_mode == "Last 60 Seconds (Live Window)" and len(plot_df) > 0:
            max_t = plot_df["ElapsedSec"].max()
            plot_df = plot_df[plot_df["ElapsedSec"] >= max(0.0, max_t - 60.0)]

        plot_df["Sec"] = plot_df["ElapsedSec"].astype(int)
        plot_df["EAR"] = plot_df["EAR"].clip(0, 0.6)
        plot_df["MAR"] = plot_df["MAR"].clip(0, 1.2)

        smooth_df = plot_df.groupby("Sec", as_index=False).agg({
            "EAR": "mean",
            "MAR": "mean",
            "PERCLOS_60s": "mean",
            "RiskScore": "max"
        })

        valid_ear = plot_df.loc[plot_df["EAR"] > 0, "EAR"]
        valid_mar = plot_df.loc[plot_df["MAR"] > 0, "MAR"]
        avg_ear = round(float(valid_ear.mean()), 3) if not valid_ear.empty else 0.0
        avg_mar = round(float(valid_mar.mean()), 3) if not valid_mar.empty else 0.0
        avg_perclos = round(float(smooth_df["PERCLOS_60s"].mean()), 1)
        avg_risk = round(float(smooth_df["RiskScore"].mean()), 1)

        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Live FPS", f"{df['FPS'].iloc[-1]:.1f}")
        m2.metric("Average EAR", f"{avg_ear:.3f}")
        m3.metric("Average MAR", f"{avg_mar:.3f}")
        m4.metric("Average PERCLOS", f"{avg_perclos:.1f}%")
        m5.metric("Average Risk Score", f"{avg_risk:.1f}")

        st.divider()

        g1, g2 = st.columns(2)
        with g1:
            st.subheader("1. Eye Aspect Ratio (EAR)")
            st.altair_chart(plot_live_metric(smooth_df, "EAR", "EAR", "#00CC96", avg_ear, y_max=0.5), use_container_width=True)
        with g2:
            st.subheader("2. Mouth Aspect Ratio (MAR)")
            st.altair_chart(plot_live_metric(smooth_df, "MAR", "MAR", "#FFA15A", avg_mar, y_max=1.0), use_container_width=True)

        g3, g4 = st.columns(2)
        with g3:
            st.subheader("3. Rolling 60s PERCLOS (%)")
            st.altair_chart(plot_live_metric(smooth_df, "PERCLOS_60s", "PERCLOS (%)", "#AB63FA", avg_perclos, y_max=100), use_container_width=True)
        with g4:
            st.subheader("4. Composite Risk Score (0–100)")
            st.altair_chart(plot_live_metric(smooth_df, "RiskScore", "Risk Score", "#19D3F3", avg_risk, y_max=100), use_container_width=True)

# SECTION 3: FLEET DIRECTORY (With Cleanup Controls)
elif section == "Fleet Directory":
    hdr_f, btn_f = st.columns([3, 1])
    with hdr_f:
        st.subheader("Recorded Fleet Sessions")
    with btn_f:
        if st.button("Clear All Demo Driver Logs", use_container_width=True):
            removed = 0
            for fpath in session_files:
                if "DRV-001" in os.path.basename(fpath):
                    try:
                        os.remove(fpath)
                        removed += 1
                    except OSError:
                        pass
            st.success(f"Removed {removed} Demo Driver log(s).")
            time.sleep(0.5)
            st.rerun()

    if not session_files:
        st.info("No recorded sessions found in `data/exports/`.")
    else:
        fleet_rows = []
        for fpath in session_files:
            try:
                tmp = pd.read_csv(fpath)
                if tmp.empty:
                    continue
                fleet_rows.append({
                    "Session File": os.path.basename(fpath),
                    "Driver Name": tmp["DriverName"].iloc[0] if "DriverName" in tmp.columns else "Demo Driver",
                    "License ID": tmp["DriverLicense"].iloc[0] if "DriverLicense" in tmp.columns else "DRV-001",
                    "Duration (s)": round(float(tmp["ElapsedSec"].max()), 1),
                    "Avg FPS": round(float(tmp["FPS"].mean()), 1),
                    "Peak Risk": round(float(tmp["RiskScore"].max()), 0),
                    "Total Yawns": int(tmp["YawnCount"].max())
                })
            except Exception:
                continue
        st.dataframe(pd.DataFrame(fleet_rows), use_container_width=True, hide_index=True)

# SECTION 4: ALERT EVENT LOG (Grouped into Clean Alert Episodes)
elif section == "Alert Event Log":
    st.subheader("Safety Alert Episodes & CSV Export")
    df = load_active_df(selected_file)
    if df is None:
        st.info("No session selected.")
    else:
        available_states = [s for s in ["ADVISORY", "WARNING", "CRITICAL HAZARD"] if s in df["State"].unique()]
        selected_states = st.multiselect(
            "Filter by Alert Severity:",
            options=["ADVISORY", "WARNING", "CRITICAL HAZARD"],
            default=available_states or ["ADVISORY", "WARNING", "CRITICAL HAZARD"]
        )

        # Group consecutive identical states into single alert episodes instead of 20 rows/sec
        df["Episode"] = (df["State"] != df["State"].shift()).cumsum()
        alert_only = df[df["State"].isin(selected_states)]

        if alert_only.empty:
            st.success("No matching alerts for the selected severity filter.")
        else:
            episodes = alert_only.groupby("Episode", as_index=False).agg(
                DriverName=("DriverName", "first"),
                DriverLicense=("DriverLicense", "first"),
                StartSec=("ElapsedSec", "min"),
                EndSec=("ElapsedSec", "max"),
                MinEAR=("EAR", "min"),
                MaxMAR=("MAR", "max"),
                PeakRisk=("RiskScore", "max"),
                State=("State", "first"),
                Action=("Action", "first")
            )
            episodes["Duration (s)"] = (episodes["EndSec"] - episodes["StartSec"]).round(1)
            episodes = episodes.drop(columns=["Episode"])
            st.dataframe(episodes, use_container_width=True, hide_index=True)

        st.download_button(
            "Download Full Session CSV",
            data=df.to_csv(index=False),
            file_name=os.path.basename(selected_file),
            mime="text/csv"
        )

if live_stream and section in ("Telemetry & Live Graphs", "Alert Event Log"):
    time.sleep(1.5)
    st.rerun()