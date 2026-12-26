from __future__ import annotations

from html import escape
from io import BytesIO

import pandas as pd
import plotly.express as px
import streamlit as st


st.set_page_config(
    page_title="Zippto | Night Owl CFO Dashboard",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp { background: #f4f7fb; color: #17243a; }
    [data-testid="stSidebar"] { background: #101d32; }
    [data-testid="stSidebar"] * { color: #e7edf6; }
    .block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1500px; }
    h1, h2, h3 { color: #14233b; letter-spacing: -0.025em; }
    [data-testid="stMetric"] {
      background: #fff; padding: 18px 20px; border: 1px solid #e5eaf1;
      border-radius: 12px; box-shadow: 0 2px 8px rgba(20,35,59,.04);
    }
    [data-testid="stMetricLabel"] { color: #65748b; }
    [data-testid="stMetricValue"] { color: #14233b; }
    div[data-testid="stAlert"] { border-radius: 10px; }
    .eyebrow { color: #61728a; font-size: .82rem; text-transform: uppercase;
      letter-spacing: .12em; font-weight: 700; }
    .subtle { color: #65748b; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown('<div class="eyebrow">ZIPPT0 · FINANCE &amp; OPERATIONS</div>', unsafe_allow_html=True)
st.title("Night Owl | CFO Dashboard")
st.caption("A decision-ready view of delivery performance, unit economics, and customer behavior.")


def guess_column(columns: list[str], candidates: tuple[str, ...]) -> str:
    normalized = {str(column).strip().lower().replace(" ", "_"): column for column in columns}
    for candidate in candidates:
        if candidate in normalized:
            return normalized[candidate]
    return ""


def select_source(label: str, columns: list[str], candidates: tuple[str, ...], key: str) -> str:
    options = ["— Not provided —", *columns]
    guess = guess_column(columns, candidates)
    default_index = options.index(guess) if guess in options else 0
    selection = st.selectbox(label, options, index=default_index, key=key)
    return "" if selection == options[0] else selection


def numeric_series(frame: pd.DataFrame, column: str) -> pd.Series:
    return pd.to_numeric(frame[column], errors="coerce").fillna(0)


def money(value: float) -> str:
    return f"${value:,.2f}"


def available_metric(label: str, value: str, help_text: str) -> None:
    st.metric(label, value if value else "—", help=help_text)


def parse_datetime(frame: pd.DataFrame, column: str) -> pd.Series:
    return pd.to_datetime(frame[column], errors="coerce", utc=True)


with st.sidebar:
    st.header("Data & filters")
    uploaded = st.file_uploader("Upload order-level data (CSV)", type=["csv"])

if uploaded is None:
    st.info(
        "Upload your actual order-level CSV to populate this dashboard. "
        "No sample or placeholder financial figures are used."
    )
    st.subheader("Source data needed")
    st.markdown(
        """
        **Required:** one row per order with an order ID, order timestamp, delivery
        status, city, and gross order value (GMV).

        **For the remaining analyses, include the corresponding actual fields:**
        customer ID (repeat rate); refund amount (net GMV and refund rate);
        promised and actual delivery timestamps (on-time rate); COGS and variable
        fulfillment/payment costs (contribution margin and city profitability);
        and a free-delivery experiment/control group (experiment comparison).
        Duplicate-order analysis uses repeated order IDs in the uploaded file.

        Upload a CSV export such as `orders.csv`. Column names can differ; map them
        in the sidebar after uploading. If financial costs or experiment assignments
        are not in this file, include them in the order export or provide a joined
        order-level export with those fields. Do not upload customer PII that is
        not needed for these calculations.
        """
    )
    st.stop()

try:
    source = pd.read_csv(BytesIO(uploaded.getvalue()))
except (UnicodeDecodeError, pd.errors.ParserError, OSError) as exc:
    st.error(f"Could not read the uploaded CSV: {exc}")
    st.stop()

if source.empty:
    st.error("The uploaded CSV contains no data rows.")
    st.stop()
if len(source.columns) == 0:
    st.error("The uploaded CSV does not contain a header row.")
    st.stop()

columns = [str(column) for column in source.columns]

with st.sidebar:
    st.subheader("Map source columns")
    with st.expander("Order basics", expanded=True):
        order_id_col = select_source("Order ID *", columns, ("order_id", "id"), "order_id")
        timestamp_col = select_source(
            "Order timestamp *", columns, ("order_timestamp", "order_time", "created_at", "order_date", "timestamp"), "order_time"
        )
        status_col = select_source("Delivery status *", columns, ("delivery_status", "status"), "status")
        city_col = select_source("City *", columns, ("city", "delivery_city"), "city")
        gmv_col = select_source("Gross order value / GMV *", columns, ("gmv", "gross_gmv", "order_value", "gross_amount"), "gmv")
        customer_col = select_source("Customer ID", columns, ("customer_id", "user_id"), "customer")
        delivered_statuses: list[str] = []
        if status_col:
            status_values = source[status_col].dropna().astype(str).unique().tolist()
            suggested = [value for value in status_values if "deliver" in value.lower()]
            delivered_statuses = st.multiselect(
                "Delivered status value(s)",
                options=sorted(status_values),
                default=suggested,
                help="Select the source values that mean an order was delivered.",
            )
    with st.expander("Financials"):
        refund_col = select_source("Refund amount", columns, ("refund_amount", "refunded_amount", "refund"), "refund")
        cogs_col = select_source("Cost of goods sold (COGS)", columns, ("cogs", "cost_of_goods_sold"), "cogs")
        variable_cost_col = select_source(
            "Variable fulfillment / payment costs",
            columns,
            ("variable_cost", "variable_costs", "fulfillment_cost", "delivery_cost"),
            "variable_cost",
        )
        delivery_fee_col = select_source(
            "Delivery fee revenue (if included in unit economics)",
            columns,
            ("delivery_fee", "delivery_fee_revenue"),
            "delivery_fee",
        )
    with st.expander("Delivery & experiment"):
        promised_col = select_source(
            "Promised delivery timestamp", columns, ("promised_delivery_at", "promised_at", "estimated_delivery_at"), "promised"
        )
        actual_col = select_source(
            "Actual delivery timestamp", columns, ("actual_delivery_at", "delivered_at", "delivery_completed_at"), "actual"
        )
        experiment_col = select_source(
            "Free-delivery experiment / control group",
            columns,
            ("free_delivery_group", "experiment_group", "delivery_promotion", "free_delivery"),
            "experiment",
        )
    night_hour = st.number_input("Night starts at (hour, 24h)", min_value=0, max_value=23, value=21)
    day_hour = st.number_input("Day starts at (hour, 24h)", min_value=0, max_value=23, value=6)

required_mapping = {
    "Order ID": order_id_col,
    "Order timestamp": timestamp_col,
    "Delivery status": status_col,
    "City": city_col,
    "Gross order value / GMV": gmv_col,
}
missing = [label for label, column in required_mapping.items() if not column]
if missing:
    st.warning("Map the required fields in the sidebar to continue: " + ", ".join(missing) + ".")
    st.stop()
if not delivered_statuses:
    st.warning("Select at least one delivered status value in the sidebar to calculate delivered-order metrics.")
    st.stop()
if int(night_hour) == int(day_hour):
    st.warning("Night start and day start cannot be the same hour.")
    st.stop()

data = source.copy()
data["__order_id"] = data[order_id_col].astype("string").str.strip()
data["__order_time"] = parse_datetime(data, timestamp_col)
data["__status"] = data[status_col].astype("string").str.strip()
data["__city"] = data[city_col].astype("string").str.strip()
data["__gmv"] = numeric_series(data, gmv_col)

valid_id = data["__order_id"].notna() & data["__order_id"].ne("")
duplicate_id = valid_id & data["__order_id"].duplicated(keep=False)
duplicate_order_ids = int(data.loc[duplicate_id, "__order_id"].nunique())
duplicate_rows = int(duplicate_id.sum())
missing_id_rows = int((~valid_id).sum())

# Exclude all rows for repeated IDs; selecting one copy would silently choose an arbitrary financial record.
unique_orders = data.loc[valid_id & ~duplicate_id].copy()
delivered = unique_orders.loc[unique_orders["__status"].isin(delivered_statuses)].copy()
invalid_timestamps = int(delivered["__order_time"].isna().sum())
delivered = delivered.dropna(subset=["__order_time"])
if delivered.empty:
    st.warning("No uniquely identified delivered orders with valid timestamps match the selected status values.")
    st.metric("Duplicate order IDs excluded", f"{duplicate_order_ids:,}")
    st.stop()

start_time = delivered["__order_time"].min().date()
end_time = delivered["__order_time"].max().date()
with st.sidebar:
    selected_dates = st.date_input(
        "Order date range (UTC)",
        value=(start_time, end_time),
        min_value=start_time,
        max_value=end_time,
    )
    city_options = sorted(delivered["__city"].dropna().unique().tolist())
    selected_cities = st.multiselect("Cities", city_options, default=city_options)

if isinstance(selected_dates, tuple) and len(selected_dates) == 2:
    date_start, date_end = selected_dates
else:
    date_start = date_end = selected_dates
filtered = delivered.loc[
    delivered["__order_time"].dt.date.between(date_start, date_end)
    & delivered["__city"].isin(selected_cities)
].copy()

if filtered.empty:
    st.warning("No delivered orders match the selected date range and cities.")
    st.stop()

filtered["__refund"] = numeric_series(filtered, refund_col) if refund_col else 0.0
filtered["__net_gmv"] = filtered["__gmv"] - filtered["__refund"]
filtered["__hour"] = filtered["__order_time"].dt.hour
filtered["__period"] = filtered["__hour"].apply(
    lambda hour: "Night" if hour >= night_hour or hour < day_hour else "Day"
)
filtered["__refund_flag"] = filtered["__refund"] > 0

st.caption(
    f"Reporting {len(filtered):,} unique delivered orders · {date_start} to {date_end} (UTC) · "
    f"{len(selected_cities):,} selected cities"
)
if duplicate_order_ids or missing_id_rows or invalid_timestamps:
    st.warning(
        f"Data quality: excluded {duplicate_order_ids:,} repeated order IDs "
        f"({duplicate_rows:,} rows), {missing_id_rows:,} rows without an order ID, "
        f"and {invalid_timestamps:,} delivered rows with invalid timestamps. "
        "Metrics use only uniquely identified orders."
    )

gross_total = float(filtered["__gmv"].sum())
net_total = float(filtered["__net_gmv"].sum()) if refund_col else None
order_count = int(filtered["__order_id"].nunique())
aov = gross_total / order_count if order_count else None

st.subheader("Executive snapshot")
kpi = st.columns(4)
kpi[0].metric("Delivered orders", f"{order_count:,}", help="Unique order IDs with a selected delivered status.")
kpi[1].metric("Net GMV", money(net_total) if net_total is not None else "—", help="Gross GMV less uploaded refund amount; unavailable without refund data.")
kpi[2].metric("Average order value", money(aov) if aov is not None else "—", help="Gross GMV divided by unique delivered orders.")
if promised_col and actual_col:
    promised = parse_datetime(filtered, promised_col)
    actual = parse_datetime(filtered, actual_col)
    valid_delivery_times = promised.notna() & actual.notna()
    on_time_pct = float((actual[valid_delivery_times] <= promised[valid_delivery_times]).mean() * 100) if valid_delivery_times.any() else None
    on_time_value = f"{on_time_pct:.1f}%" if on_time_pct is not None else "—"
else:
    on_time_pct = None
    on_time_value = "—"
kpi[3].metric("On-time delivery", on_time_value, help="Delivered orders with both timestamps present and actual delivery no later than promised.")

financial_col, customer_col_view = st.columns([1.25, 1])
with financial_col:
    st.subheader("Unit economics")
    has_costs = bool(refund_col and cogs_col and variable_cost_col)
    if has_costs:
        filtered["__cogs"] = numeric_series(filtered, cogs_col)
        filtered["__variable_cost"] = numeric_series(filtered, variable_cost_col)
        filtered["__delivery_fee"] = numeric_series(filtered, delivery_fee_col) if delivery_fee_col else 0.0
        filtered["__contribution"] = (
            filtered["__net_gmv"] + filtered["__delivery_fee"]
            - filtered["__cogs"] - filtered["__variable_cost"]
        )
        revenue_base = filtered["__net_gmv"] + filtered["__delivery_fee"]
        total_revenue_base = float(revenue_base.sum())
        total_contribution = float(filtered["__contribution"].sum())
        contribution_margin_pct = (
            total_contribution / total_revenue_base * 100 if total_revenue_base else None
        )
        fin1, fin2, fin3 = st.columns(3)
        fin1.metric("Contribution profit", money(total_contribution))
        fin2.metric("Contribution margin", f"{contribution_margin_pct:.1f}%" if contribution_margin_pct is not None else "—")
        fin3.metric("Contribution / order", money(total_contribution / order_count))
        st.caption(
            "Formula: gross GMV − refunds + delivery fee revenue − COGS − variable costs. "
            "Delivery fee is treated as zero when no delivery-fee field is mapped."
        )
    else:
        st.info("Contribution margin and city profitability require actual refund, COGS, and variable-cost fields.")
with customer_col_view:
    st.subheader("Customer & refunds")
    rate1, rate2 = st.columns(2)
    if refund_col:
        refund_order_rate = float(filtered["__refund_flag"].mean() * 100)
        rate1.metric("Refund rate", f"{refund_order_rate:.1f}%", help="Delivered orders with a positive uploaded refund amount / delivered orders.")
    else:
        rate1.metric("Refund rate", "—", help="Map an actual refund-amount field.")
    if customer_col:
        night_orders = filtered.loc[filtered["__period"] == "Night"]
        night_customers = night_orders[customer_col].dropna().astype(str)
        repeat_rate = (
            float((night_customers.value_counts() > 1).mean() * 100)
            if not night_customers.empty else None
        )
        rate2.metric(
            "Night repeat customer rate",
            f"{repeat_rate:.1f}%" if repeat_rate is not None else "—",
            help="Unique customers with more than one night delivered order / unique customers with a night delivered order.",
        )
    else:
        rate2.metric("Night repeat customer rate", "—", help="Map a customer ID field.")

st.divider()
st.subheader("Day vs. night")
period_summary = (
    filtered.groupby("__period", observed=False)
    .agg(orders=("__order_id", "nunique"), gross_gmv=("__gmv", "sum"))
    .reindex(["Day", "Night"])
    .fillna(0)
    .reset_index()
)
if refund_col:
    net_gmv_by_period = filtered.groupby("__period")["__net_gmv"].sum()
    period_summary["net_gmv"] = period_summary["__period"].map(net_gmv_by_period).fillna(0)
period_summary["aov"] = period_summary.apply(
    lambda row: row["gross_gmv"] / row["orders"] if row["orders"] else 0, axis=1
)
if has_costs:
    period_summary["contribution_per_order"] = period_summary["__period"].map(
        filtered.groupby("__period")["__contribution"].mean()
    )
chart1, chart2 = st.columns(2)
with chart1:
    fig_orders = px.bar(
        period_summary, x="__period", y="orders", color="__period",
        color_discrete_map={"Day": "#4b78c2", "Night": "#182b4b"},
        labels={"__period": "Period", "orders": "Delivered orders"},
        title="Delivered orders",
    )
    fig_orders.update_layout(showlegend=False, plot_bgcolor="white", paper_bgcolor="white", margin=dict(t=55, b=10))
    st.plotly_chart(fig_orders, use_container_width=True)
with chart2:
    fig_aov = px.bar(
        period_summary, x="__period", y="aov", color="__period",
        color_discrete_map={"Day": "#4b78c2", "Night": "#182b4b"},
        labels={"__period": "Period", "aov": "Gross AOV"},
        title="Average order value",
    )
    fig_aov.update_layout(showlegend=False, plot_bgcolor="white", paper_bgcolor="white", margin=dict(t=55, b=10))
    st.plotly_chart(fig_aov, use_container_width=True)

st.subheader("City comparison")
if has_costs:
    city_summary = (
        filtered.groupby("__city", dropna=False)
        .agg(
            orders=("__order_id", "nunique"),
            net_gmv=("__net_gmv", "sum"),
            contribution=("__contribution", "sum"),
        )
        .reset_index()
    )
    city_summary["contribution_margin_pct"] = city_summary.apply(
        lambda row: row["contribution"] / (
            float(
                (filtered.loc[filtered["__city"] == row["__city"], "__net_gmv"]
                 + filtered.loc[filtered["__city"] == row["__city"], "__delivery_fee"]).sum()
            )
        ) * 100 if (
            float(
                (filtered.loc[filtered["__city"] == row["__city"], "__net_gmv"]
                 + filtered.loc[filtered["__city"] == row["__city"], "__delivery_fee"]).sum()
            ) != 0
        ) else 0,
        axis=1,
    )
    city_chart, city_table = st.columns([1.25, 1])
    with city_chart:
        fig_city = px.bar(
            city_summary.sort_values("contribution", ascending=False),
            x="__city", y="contribution", color="contribution",
            color_continuous_scale=["#bf4b4b", "#e7b85c", "#2d8a69"],
            labels={"__city": "City", "contribution": "Contribution profit"},
            title="Contribution profit by city",
        )
        fig_city.update_layout(plot_bgcolor="white", paper_bgcolor="white", margin=dict(t=55, b=10))
        st.plotly_chart(fig_city, use_container_width=True)
    with city_table:
        st.dataframe(
            city_summary.rename(columns={
                "__city": "City", "orders": "Orders", "net_gmv": "Net GMV",
                "contribution": "Contribution profit", "contribution_margin_pct": "Contribution margin %",
            }).style.format({
                "Net GMV": "${:,.2f}", "Contribution profit": "${:,.2f}",
                "Contribution margin %": "{:.1f}%",
            }),
            use_container_width=True,
            hide_index=True,
        )
else:
    st.info("Map both COGS and variable costs to see city-level profitability.")

st.subheader("Free-delivery experiment")
if experiment_col:
    experiment_data = filtered.copy()
    experiment_data["__group"] = experiment_data[experiment_col].fillna("Unassigned").astype(str)
    experiment_summary = experiment_data.groupby("__group").agg(
        orders=("__order_id", "nunique"),
        gross_gmv=("__gmv", "sum"),
    ).reset_index()
    experiment_summary["gross_aov"] = experiment_summary["gross_gmv"] / experiment_summary["orders"]
    if refund_col:
        refund_by_group = experiment_data.groupby("__group").agg(
            net_gmv=("__net_gmv", "sum"),
            refund_orders=("__refund_flag", "sum"),
        )
        experiment_summary["net_gmv"] = experiment_summary["__group"].map(refund_by_group["net_gmv"])
        experiment_summary["refund_rate_pct"] = (
            experiment_summary["__group"].map(refund_by_group["refund_orders"])
            / experiment_summary["orders"] * 100
        )
    if has_costs:
        contribution_by_group = experiment_data.groupby("__group")["__contribution"].sum()
        experiment_summary["contribution_per_order"] = experiment_summary.apply(
            lambda row: contribution_by_group[row["__group"]] / row["orders"], axis=1
        )
    st.dataframe(
        experiment_summary.rename(columns={
            "__group": "Experiment group", "orders": "Delivered orders",
            "gross_aov": "Gross AOV", "net_gmv": "Net GMV",
            "refund_rate_pct": "Refund rate %",
            "contribution_per_order": "Contribution / order",
        }).style.format({
            "Gross AOV": "${:,.2f}", "Net GMV": "${:,.2f}",
            "Refund rate %": "{:.1f}%", "Contribution / order": "${:,.2f}",
        }),
        use_container_width=True,
        hide_index=True,
    )
    st.caption(
        "Observed group comparison only; results are not a causal estimate. "
        "Check experiment assignment, eligibility, and sample sizes before making decisions."
    )
else:
    st.info("Map a source column identifying the free-delivery treatment/control group to compare actual groups.")

st.subheader("Duplicate order analysis")
duplicate_a, duplicate_b, duplicate_c = st.columns(3)
duplicate_a.metric("Repeated order IDs", f"{duplicate_order_ids:,}")
duplicate_b.metric("Rows belonging to repeats", f"{duplicate_rows:,}")
duplicate_c.metric("Rows without order ID", f"{missing_id_rows:,}")
if duplicate_order_ids:
    duplicates = data.loc[duplicate_id].sort_values("__order_id")
    st.dataframe(duplicates.drop(columns=["__order_id", "__order_time", "__status", "__city", "__gmv"], errors="ignore"), use_container_width=True, hide_index=True)
else:
    st.caption("No repeated order IDs were found in the uploaded file.")

st.subheader("Financial insights")
insights: list[str] = []
night_orders_count = int((filtered["__period"] == "Night").sum())
day_orders_count = int((filtered["__period"] == "Day").sum())
if night_orders_count and day_orders_count:
    day_gmv = float(filtered.loc[filtered["__period"] == "Day", "__gmv"].sum())
    night_gmv = float(filtered.loc[filtered["__period"] == "Night", "__gmv"].sum())
    insights.append(
        f"Night represents {night_orders_count / order_count:.1%} of delivered orders "
        f"and {night_gmv / gross_total:.1%} of gross GMV."
        if gross_total else f"Night represents {night_orders_count / order_count:.1%} of delivered orders."
    )
if has_costs and "city_summary" in locals() and not city_summary.empty:
    best_city = city_summary.sort_values("contribution", ascending=False).iloc[0]
    worst_city = city_summary.sort_values("contribution", ascending=True).iloc[0]
    insights.append(
        f"{escape(str(best_city['__city']))} has the highest total contribution profit "
        f"({money(float(best_city['contribution']))}); "
        f"{escape(str(worst_city['__city']))} has the lowest ({money(float(worst_city['contribution']))})."
    )
if duplicate_order_ids:
    insights.append(
        f"{duplicate_order_ids:,} repeated order IDs were excluded from performance metrics; "
        "review the duplicate table before finalizing reported totals."
    )
if not insights:
    insights.append("Add date, refund, cost, and customer source fields to unlock additional verified financial insights.")
for insight in insights:
    st.markdown(f"- {insight}", unsafe_allow_html=True)

st.subheader("Download reports")
report_rows = [
    {"Metric": "Delivered orders", "Value": order_count, "Unit": "orders"},
    {"Metric": "Gross GMV", "Value": gross_total, "Unit": "currency (source units)"},
    {"Metric": "Average order value", "Value": aov, "Unit": "currency (source units)"},
    {"Metric": "Net GMV", "Value": net_total, "Unit": "currency (source units)" if net_total is not None else "unavailable: refund data not mapped"},
    {"Metric": "On-time delivery", "Value": on_time_pct, "Unit": "%" if on_time_pct is not None else "unavailable: delivery timestamps not mapped"},
    {"Metric": "Refund rate", "Value": refund_order_rate if refund_col else None, "Unit": "%" if refund_col else "unavailable: refund data not mapped"},
    {"Metric": "Night repeat customer rate", "Value": repeat_rate if customer_col else None, "Unit": "%" if customer_col else "unavailable: customer ID not mapped"},
    {"Metric": "Repeated order IDs excluded", "Value": duplicate_order_ids, "Unit": "order IDs"},
]
if has_costs:
    report_rows.extend([
        {"Metric": "Contribution profit", "Value": total_contribution, "Unit": "currency (source units)"},
        {"Metric": "Contribution margin", "Value": contribution_margin_pct, "Unit": "%" if contribution_margin_pct is not None else "unavailable: zero revenue base"},
    ])
report_csv = pd.DataFrame(report_rows).to_csv(index=False).encode("utf-8")
filtered_csv = filtered.drop(
    columns=[column for column in filtered.columns if column.startswith("__")],
    errors="ignore",
).to_csv(index=False).encode("utf-8")
download_a, download_b = st.columns(2)
with download_a:
    st.download_button("Download KPI report (CSV)", report_csv, "zippto_cfo_kpi_report.csv", "text/csv")
with download_b:
    st.download_button("Download filtered orders (CSV)", filtered_csv, "zippto_filtered_orders.csv", "text/csv")

st.caption(
    "All figures are calculated from the uploaded file and current filters. "
    "Currency symbols are illustrative formatting; amounts remain in the source dataset's currency and units."
)
