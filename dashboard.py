import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import tinytuya
from datetime import datetime
from streamlit_autorefresh import st_autorefresh
import os
import threading  # ✅ Added for safe timeout

# ----------------- Config & Device Setup ------------------
st.set_page_config(page_title="Energy Dashboard | Shahida", layout="wide")

DEVICE_ID = "bf1fb51a6032098478au4s"
LOCAL_KEY = "ZD@.!(|l[$V|3K=F"
LOCAL_IP = "192.168.68.107"
VERSION = 3.5

unit_cost_bdt = 6
csv_path = "energy_history.csv"

# Safe device setup
try:
    device = tinytuya.OutletDevice(DEVICE_ID, LOCAL_IP, LOCAL_KEY)
    device.set_version(VERSION)
except Exception as e:
    st.warning(f"⚠️ Device not reachable: {e}")
    device = None

# ----------------- Session State Init -------------------
if 'history' not in st.session_state:
    if os.path.exists(csv_path):
        st.session_state.history = pd.read_csv(csv_path, parse_dates=['Time']).to_dict('records')
    else:
        st.session_state.history = []

if 'on_time' not in st.session_state:
    st.session_state.on_time = None

if 'duration_minutes' not in st.session_state:
    st.session_state.duration_minutes = 0

if 'last_update_time' not in st.session_state:
    st.session_state.last_update_time = datetime.now()

if 'accumulated_kwh' not in st.session_state:
    st.session_state.accumulated_kwh = 0.0

# ----------------- Fetch Device Status with Timeout -------------------
def fetch_device_status_with_timeout(timeout=2.0):
    result = {}

    def target():
        try:
            result['status'] = device.status()
        except Exception as e:
            result['error'] = str(e)

    thread = threading.Thread(target=target)
    thread.start()
    thread.join(timeout)

    if thread.is_alive():
        return None, "Timeout: device not responding"
    if 'error' in result:
        return None, result['error']
    return result['status'], None

# ----------------- Helper Functions -------------------
def get_device_status():
    try:
        if device is None:
            raise ConnectionError("Device is not available.")

        # ✅ Use safe fetch
        status, error = fetch_device_status_with_timeout()
        if error:
            st.warning(f"Device error: {error}")
            return False, 0, 0, 0, 0, 0, 0

        dps = status.get('dps', {})

        power_on = dps.get('1', False)
        power = dps.get('19', 0) / 10.0
        voltage = dps.get('20', 0) / 10.0
        current = dps.get('18', 0) / 1000.0

        current_time = datetime.now()
        delta_time_hours = (current_time - st.session_state.last_update_time).total_seconds() / 3600.0
        st.session_state.last_update_time = current_time

        incremental_kwh = (power / 1000.0) * delta_time_hours
        st.session_state.accumulated_kwh += incremental_kwh

        current_ma = current * 1000.0
        cost = st.session_state.accumulated_kwh * unit_cost_bdt

        if power_on:
            if not st.session_state.on_time:
                st.session_state.on_time = datetime.now()
            else:
                st.session_state.duration_minutes = int((datetime.now() - st.session_state.on_time).total_seconds() / 60)
        else:
            st.session_state.on_time = None
            st.session_state.duration_minutes = 0

        return power_on, power, voltage, current_ma, st.session_state.accumulated_kwh, cost, st.session_state.duration_minutes
    except Exception as e:
        st.warning(f"Error: {e}")
        return False, 0, 0, 0, 0, 0, 0

def update_history_row():
    now = datetime.now()
    status = get_device_status()
    record = {
        "Time": now,
        "Current (mA)": status[3],
        "Voltage (V)": status[2],
        "Power (W)": status[1],
        "Energy (kWh)": status[4],
        "Cost (BDT)": status[5],
        "Duration (min)": status[6]
    }
    if len(st.session_state.history) == 0 or (now - pd.to_datetime(st.session_state.history[-1]['Time'])).total_seconds() >= 60:
        st.session_state.history.append(record)
        df = pd.DataFrame(st.session_state.history)
        df.to_csv(csv_path, index=False)
    else:
        df = pd.DataFrame(st.session_state.history)

    df = df.dropna(subset=["Current (mA)", "Voltage (V)", "Power (W)", "Energy (kWh)", "Cost (BDT)"])
    df = df[~((df["Power (W)"] == 0) & (df["Current (mA)"] == 0) & (df["Voltage (V)"] == 0))]
    return df, status

def toggle_device(state: bool):
    try:
        if device is None:
            raise ConnectionError("Device is not available.")
        device.turn_on() if state else device.turn_off()
        st.success(f"Device turned {'ON' if state else 'OFF'}")
    except Exception as e:
        st.error(f"Error toggling device: {e}")

# ----------------- Auto Refresh -------------------
st_autorefresh(interval=60000, limit=None, key="refresh")

# ----------------- Header -------------------
col1, col2 = st.columns([6, 1])
with col2:
    st.image("download.jpeg", caption="👩 Shahida", width=120)

with col1:
    st.markdown("""
        <h1 style='font-family: "Segoe UI"; color: #2E8BC0;'>⚡ Shahida's Smart Energy Dashboard</h1>
        <p style='font-size:16px; color: #333;'>Real-time monitoring & cost analytics of your smart devices.</p>
    """, unsafe_allow_html=True)

# ----------------- Control Panel -------------------
st.markdown("---")
control_col1, control_col2 = st.columns(2)
with control_col1:
    st.button("🔌 Turn ON Device", on_click=toggle_device, args=(True,), key="on_button")
with control_col2:
    st.button("💡 Turn OFF Device", on_click=toggle_device, args=(False,), key="off_button")

# ----------------- Status & Metrics -------------------
df, status = update_history_row()
power_on, power, voltage, current_ma, kwh, cost, duration = status

st.markdown("""
    <style>
        .metric-box {
            background: linear-gradient(145deg, #FFEAEA, #FDEDED);
            padding: 20px;
            border-radius: 15px;
            text-align: center;
            box-shadow: 0 4px 8px rgba(0,0,0,0.05);
        }
        .metric-label {
            font-size: 1.1rem;
            color: #000000;
        }
        .metric-value {
            font-size: 1.6rem;
            font-weight: bold;
            color: #000000;
        }
    </style>
""", unsafe_allow_html=True)

metric_rows = st.columns(5)
metric_data = [
    ("Current", f"{current_ma:.2f} mA"),
    ("Power", f"{power:.2f} W"),
    ("Voltage", f"{voltage:.2f} V"),
    ("Energy", f"{kwh:.6f} kWh"),
    ("Cost", f"{cost:.4f} BDT"),
]

for col, (label, value) in zip(metric_rows, metric_data):
    col.markdown(f"""
        <div class='metric-box'>
            <div class='metric-label'>{label}</div>
            <div class='metric-value'>{value}</div>
        </div>
    """, unsafe_allow_html=True)

status_color = "#4CAF50" if power_on else "#E53935"
st.markdown(f"<h3 style='color:{status_color}; text-align:center;'>Device is {'ON' if power_on else 'OFF'}</h3>", unsafe_allow_html=True)

# ----------------- Live Graph -------------------
st.markdown("### 📊 Power Parameters Over Time")
if not df.empty:
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(df['Time'], df['Current (mA)'], label="Current (mA)", color="#8E44AD", linewidth=2)
    ax.plot(df['Time'], df['Voltage (V)'], label="Voltage (V)", color="#E67E22", linewidth=2)
    ax.plot(df['Time'], df['Power (W)'], label="Power (W)", color="#3498DB", linewidth=2)
    ax.plot(df['Time'], df['Energy (kWh)'], label="Energy (kWh)", color="#27AE60", linewidth=2)
    ax.plot(df['Time'], df['Cost (BDT)'], label="Cost (BDT)", color="#C0392B", linewidth=2)
    ax.set_xlabel("Time")
    ax.set_ylabel("Values")
    ax.legend()
    ax.grid(True)
    plt.xticks(rotation=45)
    plt.tight_layout()
    st.pyplot(fig)

    # ----------------- Summary Statistics -------------------
    st.markdown("### 📊 Historical Summary Statistics")
    summary_df = df[["Current (mA)", "Voltage (V)", "Power (W)", "Energy (kWh)", "Cost (BDT)"]].describe().T
    summary_df["median"] = df[["Current (mA)", "Voltage (V)", "Power (W)", "Energy (kWh)", "Cost (BDT)"]].median()
    summary_df = summary_df[["count", "mean", "median", "std", "min", "25%", "50%", "75%", "max"]]
    summary_df.index.name = "Parameter"
    st.dataframe(summary_df.style.format("{:.4f}"))

# ----------------- CSV Export -------------------
with open(csv_path, "rb") as f:
    st.download_button(label="📥 Download CSV Report", data=f, file_name="shahida_energy_history.csv", mime="text/csv")

# ----------------- Historical Graph Button -------------------
if st.button("📈 Show Historical Graphs"):
    st.markdown("### Parameter Trends (1-Minute Interval)")
    for metric, color in zip(["Current (mA)", "Voltage (V)", "Power (W)", "Energy (kWh)", "Cost (BDT)"],
                              ["#8E44AD", "#E67E22", "#3498DB", "#27AE60", "#C0392B"]):
        st.markdown(f"#### {metric}")
        fig, ax = plt.subplots(figsize=(10, 3))
        ax.plot(df['Time'], df[metric], color=color, linewidth=2)
        ax.set_xlabel("Time")
        ax.set_ylabel(metric)
        ax.grid(True)
        plt.xticks(rotation=45)
        st.pyplot(fig)

# ----------------- Enhanced Parameter Visualizations -------------------
if st.button("📊 Show Parameter Visualizations"):
    st.markdown("### 📌 Distinct Visualizations for Each Parameter")

    st.markdown("#### 📈 Current (mA) Over Time")
    st.line_chart(df.set_index('Time')["Current (mA)"])

    st.markdown("#### 🟩 Voltage (V) Area Visualization")
    st.area_chart(df.set_index('Time')["Voltage (V)"])

    st.markdown("#### 📊 Power (W) Last 10 Readings (Horizontal Bar)")
    fig_power, ax_power = plt.subplots()
    last10 = df.tail(10)
    ax_power.barh(last10['Time'].dt.strftime('%H:%M'), last10['Power (W)'], color="#3498DB")
    ax_power.set_xlabel("Power (W)")
    st.pyplot(fig_power)

    st.markdown("#### 🏷️ Energy (kWh) Distribution Histogram")
    fig_energy, ax_energy = plt.subplots()
    ax_energy.hist(df["Energy (kWh)"], bins=10, color="#27AE60", edgecolor='black')
    ax_energy.set_xlabel("Energy (kWh)")
    ax_energy.set_ylabel("Frequency")
    st.pyplot(fig_energy)

    st.markdown("#### 💰 Cost (BDT) Scatter Plot Over Time")
    fig_cost, ax_cost = plt.subplots()
    ax_cost.scatter(df['Time'], df['Cost (BDT)'], color="#C0392B")
    ax_cost.set_xlabel("Time")
    ax_cost.set_ylabel("Cost (BDT)")
    plt.xticks(rotation=45)
    st.pyplot(fig_cost)

st.caption("👩‍💻 Dashboard by Shahida | Powered by Streamlit + Tuya")

