# Snowflake + dbt Analytics

A layered analytics-engineering project: synthetic e-commerce data modeled with
**dbt on Snowflake** — staging views, an intermediate order-payments model,
incremental revenue marts, customer lifetime value, product performance, an
SCD2 customer snapshot, and dbt data tests at every layer.

![Architecture](docs/architecture.gif)

## What this demonstrates

- **Layered modeling** — raw seeds → staging → intermediate → marts, one
  responsibility per layer.
- **Incremental mart** — `fct_daily_revenue` uses dbt's incremental
  materialization with `unique_key='revenue_date'` and Snowflake `merge`
  strategy, so new days are merged in without rebuilding history.
- **SCD2 snapshot** — `customers_snapshot` tracks customer `segment` and
  `city` changes with dbt's check strategy.
- **Data tests** — `unique`, `not_null`, `relationships`, and
  `accepted_values` schema tests, plus singular tests for negative revenue
  and payments that do not match order totals.
- **Messy-data handling** — a re-delivered duplicate payment row is deduped
  in staging (latest `loaded_at` wins); cancelled, refunded, and pending
  orders never reach the marts; a negative refund payment is excluded from
  revenue.
- **Macros** — `safe_divide` and `cents_to_dollars` helpers.

## Model lineage

| Layer | Model | Materialization | Purpose |
| --- | --- | --- | --- |
| Raw | `raw_customers`, `raw_products`, `raw_orders`, `raw_payments` | seeds | Synthetic source data |
| Staging | `stg_customers`, `stg_products`, `stg_orders`, `stg_payments` | views | Clean, typed, deduped |
| Intermediate | `int_order_payments` | view | Completed orders with successful payments rolled up |
| Marts | `fct_daily_revenue` | incremental (merge) | Daily orders, units, revenue, avg order value |
| Marts | `dim_customer_lifetime_value` | table | Per-customer orders and lifetime value |
| Marts | `product_performance` | table | Per-product units, revenue, revenue rank |
| Snapshot | `customers_snapshot` | snapshot (check) | SCD2 history of segment/city |

## Validation results

![Validation results](validation/results.gif)

Local validation executed equivalent SQL logic on the synthetic seeds
(SQLite, Python standard library). **No live Snowflake account was used** —
see Limitations. Full detail: [validation/validation-results.md](validation/validation-results.md).

- Seed rows: 8 customers, 6 products, 18 orders, 17 payments
- Completed orders in marts: **15** (1 cancelled, 1 refunded, 1 pending excluded)
- Duplicate payment rows deduped in staging: **1**
- Units sold: **25** · Gross revenue: **2,469.22**
- Daily revenue: 2026-12-18 → 528.89 · 12-19 → 563.35 · 12-20 → 253.95 ·
  12-21 → 509.68 · 12-22 → 613.35
- Top product: **Standing Desk** (2 units, 798.00)
- Top customer by lifetime value: **Sofia Nguyen** (3 orders, 583.93)
- Data-quality checks mirroring the dbt tests: **15/15 passed**
- Incremental second batch (+2 orders on 2026-12-23): daily rows 5 → 6,
  gross revenue 2,469.22 → **2,649.11**, merged on `revenue_date` with no
  double counting
- Snapshot change detection: 1 customer changed city/segment → 9 snapshot
  rows, 8 current

## Run it locally (validation only)

```bash
python validation/run_validation.py
python -m unittest discover -s tests -p 'test_*.py' -v
```

## Run it on Snowflake with dbt

1. Run [snowflake/setup.sql](snowflake/setup.sql) once to create the
   warehouse, database, schemas, role, file format, and stage.
2. Copy `profiles.yml.example` to `~/.dbt/profiles.yml` and set the
   `SNOWFLAKE_*` environment variables (never commit real credentials).
3. Install dbt: `pip install dbt-snowflake`
4. Build and test:

```bash
dbt seed
dbt snapshot
dbt build
```

## Limitations

- The dbt models target Snowflake, but validation here ran equivalent SQL
  locally in SQLite because no Snowflake account was used for this project.
  Snowflake-specific syntax (`qualify`, `::number`, merge strategy) is
  written for Snowflake and was not executed against a live warehouse.
- Seed data is small and synthetic by design; it demonstrates modeling,
  testing, incremental, and snapshot patterns rather than scale.
- Currency is unitless synthetic amounts.
