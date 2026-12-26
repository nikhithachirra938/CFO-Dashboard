# Zippto Night Owl CFO Dashboard

An interactive Streamlit dashboard for CFO-level delivery, customer, and unit-economics analysis. All reported figures are calculated from the uploaded order data; the application does not include sample financial data.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Open the local URL printed by Streamlit, then upload an order-level CSV. Column names do not need to match the examples below: map the available columns in the sidebar.

## Data to provide

There are currently no project datasets in this repository. To use the dashboard, upload an actual order-level CSV (for example, `orders.csv`) with at least:

| Required field | Purpose |
| --- | --- |
| Order ID | Unique order counts and duplicate analysis |
| Order timestamp | Date filters and day/night classification |
| Delivery status | Select the values that mean “delivered” |
| City | City filter and comparison |
| Gross order value / GMV | Gross GMV and average order value |

Include these actual source fields to enable the corresponding metrics:

| Additional field(s) | Metrics enabled |
| --- | --- |
| Refund amount (positive refunded amount) | Net GMV and refund rate |
| Customer ID | Night repeat-customer rate |
| Promised and actual delivery timestamps | On-time delivery percentage |
| Refund amount, COGS, and variable fulfillment/payment costs | Contribution profit, contribution margin, and city profitability |
| Free-delivery experiment/control group | Free-delivery group comparison |
| Delivery-fee revenue, if included in your unit-economics definition | Contribution calculation includes the fee revenue |

The CSV should have one row per order and costs/refunds should use consistent currency units. If the source data is split across files, join it into an order-level export using the order ID before uploading. Do not include unnecessary customer personal information.

## Calculation definitions

- **Delivered orders:** distinct order IDs with a selected delivered status.
- **Gross GMV:** sum of the mapped gross order value.
- **Net GMV:** gross GMV less mapped refund amounts. Not shown when refund data is unavailable.
- **Average order value:** gross GMV divided by delivered orders.
- **Day/night:** uses the order timestamp in UTC. Night starts at the selected hour (default 21:00) and continues until the selected day-start hour (default 06:00).
- **On-time delivery:** orders with both timestamps present where actual delivery is no later than promised delivery.
- **Refund rate:** delivered orders with a positive refund amount divided by delivered orders.
- **Night repeat-customer rate:** night customers with more than one delivered night order divided by all identified night customers.
- **Contribution profit:** gross GMV − refunds + mapped delivery-fee revenue − COGS − variable costs. Delivery-fee revenue is treated as zero if not mapped. Contribution results are withheld unless refund, COGS, and variable-cost columns are mapped.
- **Contribution margin:** contribution profit divided by net GMV plus delivery-fee revenue.
- **Duplicate orders:** every row belonging to an order ID repeated in the uploaded file is flagged and excluded from performance metrics. The dashboard does not arbitrarily choose which duplicate financial record to keep.
- **Free-delivery comparison:** observed metrics by the mapped group only; this is not a causal estimate.

Metrics are unavailable when their required fields are not supplied. The date filter and timestamp parsing use UTC; check the source timezone before interpreting day/night or delivery punctuality. Values retain the source dataset's currency and units.

## Reports

Download the current filtered KPI summary and filtered order records as CSV from the dashboard.
