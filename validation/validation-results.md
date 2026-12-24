# Validation Results

Local validation run on synthetic seed data. The dbt models target Snowflake;
this run executed equivalent SQL logic in SQLite (Python standard library).
**No live Snowflake account was used.**

## Headline numbers

- Seed rows: customers 8, products 6, orders 18, payments 17
- Completed orders in marts: 15
- Excluded orders: cancelled 1, pending 1, refunded 1
- Duplicate payment rows deduped in staging: 1
- Units sold: 25
- Gross revenue: 2469.22
- Top product: Standing Desk (2 units, 798.00)
- Top customer by lifetime value: Sofia Nguyen (3 orders, 583.93)
- Data-quality checks passed: 15/15

## Daily revenue

| Date | Orders | Units | Gross revenue |
| --- | ---: | ---: | ---: |
| 2026-12-18 | 3 | 4 | 528.89 |
| 2026-12-19 | 3 | 5 | 563.35 |
| 2026-12-20 | 2 | 3 | 253.95 |
| 2026-12-21 | 3 | 8 | 509.68 |
| 2026-12-22 | 4 | 5 | 613.35 |

## Incremental second batch

- Added 2 completed orders for 2026-12-23 (179.89 revenue)
- fct_daily_revenue rows: 5 -> 6
- Gross revenue: 2469.22 -> 2649.11 (merge on revenue_date, no double count)

## Snapshot (SCD2) change detection

- Customers changed (city/segment): 1
- Snapshot rows after change: 9 (8 current)

## Data-quality checks (mirroring dbt schema + singular tests)

- [PASS] unique stg_customers.customer_id (failures: 0)
- [PASS] unique stg_products.product_id (failures: 0)
- [PASS] unique stg_orders.order_id (failures: 0)
- [PASS] unique stg_payments.payment_id (after dedupe) (failures: 0)
- [PASS] unique int_order_payments.order_id (failures: 0)
- [PASS] unique fct_daily_revenue.revenue_date (failures: 0)
- [PASS] not_null key columns (failures: 0)
- [PASS] relationships orders->customers (failures: 0)
- [PASS] relationships orders->products (failures: 0)
- [PASS] relationships payments->orders (failures: 0)
- [PASS] accepted_values order status (failures: 0)
- [PASS] accepted_values customer segment (failures: 0)
- [PASS] accepted_values payment status (failures: 0)
- [PASS] singular: no negative daily revenue (failures: 0)
- [PASS] singular: payments match order totals (failures: 0)
