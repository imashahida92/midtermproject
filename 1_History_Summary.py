import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import os
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="Energy History Summary", layout="wide")
st_autorefresh(interval=60000, limit=None, key="history_refresh")

st.title("📊 Energy Usage History & Summary")

csv_path = "energy_history.csv"

# ---------- Top Device ON Duration Timer Box ----------
if 'duration_minutes' not in st.session_state:
    st.session_state.duration_minutes = 0  # Default fallback if missing

st.markdown(f"""
<div style='
    background-color: #e3f2fd;
    padding: 15px;
    border-radius: 25px;
    text-align: center;
    font-size: 1.5rem;
    margin-bottom: 20px;
    border: 2px solid #90caf9;
'>
    ⏱️ Device ON Duration: <strong>{st.session_state.duration_minutes} min</strong>
</div>
""", unsafe_allow_html=True)

# ---------- Main CSV Handling ----------
if os.path.exists(csv_path):
    df = pd.read_csv(csv_path)

    # ✅ Robust datetime parsing and cleaning
    df['Time'] = pd.to_datetime(df['Time'], errors='coerce')
    df.dropna(subset=['Time'], inplace=True)

    # ✅ Ensure expected columns exist
    expected_cols = ["Time", "Current (mA)", "Voltage (V)", "Power (W)", "Energy (kWh)", "Cost (BDT)"]
    missing_cols = [col for col in expected_cols if col not in df.columns]
    if missing_cols:
        st.error(f"Missing required columns: {missing_cols}")
        st.stop()

    st.subheader("Raw Data")
    with st.expander("Show Last 100 Rows"):
        st.dataframe(df.tail(100), use_container_width=True)

    st.subheader("📆 Filter by Date Range")
    min_date = df["Time"].min().date()
    max_date = df["Time"].max().date()
    start_date, end_date = st.date_input("Select Range", [min_date, max_date], min_value=min_date, max_value=max_date)

    # ✅ Expand end date to include entire day
    start_datetime = pd.to_datetime(start_date)
    end_datetime = pd.to_datetime(end_date) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
    filtered_df = df[(df["Time"] >= start_datetime) & (df["Time"] <= end_datetime)]

    st.caption(f"Filtering data from **{start_datetime}** to **{end_datetime}**")
    st.write(f"✅ Filtered rows: {len(filtered_df)}")

    if not filtered_df.empty:
        st.subheader("🔍 Summary Statistics")
        with st.expander("Show Stats"):
            st.write(filtered_df.describe())

        st.subheader("📈 Energy and Cost Trends")
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.plot(filtered_df["Time"], filtered_df["Energy (kWh)"], label="Energy", color="green", linewidth=2)
        ax.plot(filtered_df["Time"], filtered_df["Cost (BDT)"], label="Cost", color="red", linewidth=2)
        ax.set_xlabel("Time")
        ax.set_ylabel("Value")
        ax.legend()
        plt.xticks(rotation=45)
        plt.tight_layout()
        st.pyplot(fig)

        st.subheader("⚡ Power vs. Time")
        fig_p, ax_p = plt.subplots(figsize=(10, 5))
        ax_p.plot(filtered_df["Time"], filtered_df["Power (W)"], label="Power", color="blue", linewidth=2)
        ax_p.set_xlabel("Time")
        ax_p.set_ylabel("Power (W)")
        plt.xticks(rotation=45)
        plt.tight_layout()
        st.pyplot(fig_p)

        st.subheader("🔌 Current vs. Voltage")
        fig_cv, ax_cv = plt.subplots(figsize=(8, 5))
        sns.scatterplot(data=filtered_df, x="Voltage (V)", y="Current (mA)", ax=ax_cv, color="purple")
        ax_cv.set_title("Current vs. Voltage")
        st.pyplot(fig_cv)

        st.subheader("🔍 Insights")

        # ✅ Safe Energy and Cost Calculation
        energy_series = pd.to_numeric(filtered_df["Energy (kWh)"], errors="coerce").dropna()
        cost_series = pd.to_numeric(filtered_df["Cost (BDT)"], errors="coerce").dropna()

        total_energy = energy_series.iloc[-1] - energy_series.iloc[0] if len(energy_series) >= 2 else 0.0
        total_cost = cost_series.iloc[-1] - cost_series.iloc[0] if len(cost_series) >= 2 else 0.0

        st.metric("Max Power", f"{filtered_df['Power (W)'].max():.2f} W")
        st.metric("Total Energy", f"{total_energy:.4f} kWh")
        st.metric("Total Cost", f"৳{total_cost:.2f}")

        st.subheader("📊 Correlation Heatmap")
        fig2, ax2 = plt.subplots()
        sns.heatmap(filtered_df.drop(columns=["Time"]).corr(), annot=True, cmap="coolwarm", ax=ax2)
        st.pyplot(fig2)

        # 🔽 Dropdown-controlled multi-plot section
        st.subheader("📊 Explore Metric Relationships")

        plot_options = {
            "Voltage vs Time": ("Time", "Voltage (V)"),
            "Current vs Time": ("Time", "Current (mA)"),
            "Power vs Time": ("Time", "Power (W)"),
            "Energy vs Time": ("Time", "Energy (kWh)"),
            "Cost vs Time": ("Time", "Cost (BDT)"),
            "Voltage vs Current": ("Voltage (V)", "Current (mA)"),
            "Voltage vs Power": ("Voltage (V)", "Power (W)"),
            "Current vs Power": ("Current (mA)", "Power (W)"),
            "Energy vs Cost": ("Energy (kWh)", "Cost (BDT)"),
        }

        selected_plots = st.multiselect(
            "Select the metric relationships to visualize:",
            options=list(plot_options.keys()),
            default=["Voltage vs Time", "Current vs Time", "Power vs Time"]
        )

        col1, col2 = st.columns(2)
        col_toggle = True

        for title in selected_plots:
            x, y = plot_options[title]
            fig, ax = plt.subplots(figsize=(6, 4))
            sns.lineplot(data=filtered_df, x=x, y=y, ax=ax, marker="o", linewidth=2)
            ax.set_title(f"{y} vs {x}")
            ax.set_xlabel(x)
            ax.set_ylabel(y)
            ax.grid(True)
            plt.xticks(rotation=45)

            if col_toggle:
                col1.pyplot(fig)
            else:
                col2.pyplot(fig)
            col_toggle = not col_toggle

        # ------------------ New Pie Charts Section ------------------
        if st.button("📊 Show Summary Pie Charts"):
            st.subheader("📊 Energy & Cost Distribution")

            pie_col1, pie_col2 = st.columns(2)

            # Pie Chart 1: Energy vs Cost Distribution
            pie_data = pd.DataFrame({
                "Label": ["Total Energy (kWh)", "Total Cost (BDT)"],
                "Value": [total_energy, total_cost]
            })

            fig_pie1, ax_pie1 = plt.subplots()
            ax_pie1.pie(pie_data["Value"], labels=pie_data["Label"], autopct='%1.1f%%', startangle=90, colors=["#2ecc71", "#e74c3c"])
            ax_pie1.set_title("Energy vs Cost Distribution")
            pie_col1.pyplot(fig_pie1)

            # Pie Chart 2: Power Level Distribution (Binned)
            power_bins = pd.cut(filtered_df["Power (W)"], bins=[0, 100, 200, 300, 400, 500, filtered_df["Power (W)"].max()])
            power_dist = power_bins.value_counts().sort_index()

            fig_pie2, ax_pie2 = plt.subplots()
            ax_pie2.pie(power_dist.values, labels=[str(b) for b in power_dist.index], autopct='%1.1f%%', startangle=90, colors=sns.color_palette("Pastel1"))
            ax_pie2.set_title("Power Level Distribution")
            pie_col2.pyplot(fig_pie2)

            # Pie Chart 3: Current Consumption Distribution
            st.subheader("🔌 Current Consumption Share")
            current_bins = pd.cut(filtered_df["Current (mA)"], bins=5)
            current_dist = current_bins.value_counts().sort_index()

            fig_pie3, ax_pie3 = plt.subplots()
            ax_pie3.pie(current_dist.values, labels=[str(b) for b in current_dist.index], autopct='%1.1f%%', startangle=90, colors=sns.color_palette("Set3"))
            ax_pie3.set_title("Current Consumption Distribution")
            st.pyplot(fig_pie3)

    else:
        st.warning("⚠️ No data available for the selected date range.")

else:
    st.error("❌ CSV file not found. Please ensure `energy_history.csv` exists in the app directory.")

# Device status display
if 'power_on' in st.session_state:
    device_status = "🟢 ON" if st.session_state.power_on else "🔴 OFF"
    st.markdown(f"**Device Status: {device_status}**")
