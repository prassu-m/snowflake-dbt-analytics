"""Local validation for snowflake-dbt-analytics.

No live Snowflake account is used. This script loads the synthetic seed CSVs
into SQLite and executes SQL equivalent to the dbt staging / intermediate /
mart models, mirrors the dbt schema + singular tests as data-quality checks,
then exercises an incremental second batch and an SCD2 snapshot change.
Results are written to validation/validation-results.json and .md.
"""
import csv
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEEDS = ROOT / "seeds"
OUT_JSON = ROOT / "validation" / "validation-results.json"
OUT_MD = ROOT / "validation" / "validation-results.md"

TABLES = {
    "raw_customers": ["customer_id", "customer_name", "city", "segment", "signup_date"],
    "raw_products": ["product_id", "product_name", "category", "list_price"],
    "raw_orders": ["order_id", "customer_id", "product_id", "order_date",
                   "quantity", "unit_price", "status"],
    "raw_payments": ["payment_id", "order_id", "payment_date", "amount",
                     "payment_method", "status", "loaded_at"],
}


def load_seeds(conn):
    counts = {}
    for table, cols in TABLES.items():
        conn.execute(f"create table {table} ({', '.join(cols)})")
        with open(SEEDS / f"{table}.csv", newline="") as fh:
            rows = list(csv.DictReader(fh))
        conn.executemany(
            f"insert into {table} values ({', '.join('?' * len(cols))})",
            [[row[c] for c in cols] for row in rows],
        )
        counts[table] = len(rows)
    return counts


def build_models(conn):
    conn.executescript(
        """
        create view stg_customers as
        select customer_id, trim(customer_name) customer_name, trim(city) city,
               lower(segment) segment, signup_date
        from raw_customers;
        create view stg_products as
        select product_id, trim(product_name) product_name, trim(category) category,
               cast(list_price as real) list_price
        from raw_products;
        create view stg_orders as
        select order_id, customer_id, product_id, order_date,
               cast(quantity as integer) quantity,
               cast(unit_price as real) unit_price,
               round(cast(quantity as integer) * cast(unit_price as real), 2) order_total,
               lower(status) status
        from raw_orders;
        create view stg_payments as
        select payment_id, order_id, payment_date, cast(amount as real) amount,
               lower(payment_method) payment_method, lower(status) status
        from (
            select *, row_number() over (
                partition by payment_id order by loaded_at desc) rn
            from raw_payments
        ) where rn = 1;
        create view int_order_payments as
        select o.order_id, o.customer_id, o.product_id, o.order_date, o.quantity,
               o.unit_price, o.order_total,
               coalesce(p.paid_amount, 0) paid_amount,
               coalesce(p.payment_count, 0) payment_count
        from stg_orders o
        left join (
            select order_id, sum(amount) paid_amount, count(*) payment_count
            from stg_payments where status = 'success' group by order_id
        ) p on p.order_id = o.order_id
        where o.status = 'completed';
        create table fct_daily_revenue as
        select order_date revenue_date, count(distinct order_id) order_count,
               count(distinct customer_id) customer_count, sum(quantity) units_sold,
               round(sum(paid_amount), 2) gross_revenue,
               round(sum(paid_amount) / count(distinct order_id), 2) avg_order_value
        from int_order_payments group by order_date;
        create table dim_customer_lifetime_value as
        select c.customer_id, c.customer_name, c.city, c.segment,
               count(distinct o.order_id) order_count,
               round(coalesce(sum(o.paid_amount), 0), 2) lifetime_value,
               min(o.order_date) first_order_date, max(o.order_date) last_order_date
        from stg_customers c
        left join int_order_payments o on o.customer_id = c.customer_id
        group by c.customer_id, c.customer_name, c.city, c.segment;
        create table product_performance as
        select p.product_id, p.product_name, p.category,
               count(distinct o.order_id) order_count,
               coalesce(sum(o.quantity), 0) units_sold,
               round(coalesce(sum(o.paid_amount), 0), 2) gross_revenue
        from stg_products p
        left join int_order_payments o on o.product_id = p.product_id
        group by p.product_id, p.product_name, p.category;
        """
    )


CHECKS = [
    ("unique stg_customers.customer_id",
     "select count(*) from (select customer_id from stg_customers group by 1 having count(*) > 1)"),
    ("unique stg_products.product_id",
     "select count(*) from (select product_id from stg_products group by 1 having count(*) > 1)"),
    ("unique stg_orders.order_id",
     "select count(*) from (select order_id from stg_orders group by 1 having count(*) > 1)"),
    ("unique stg_payments.payment_id (after dedupe)",
     "select count(*) from (select payment_id from stg_payments group by 1 having count(*) > 1)"),
    ("unique int_order_payments.order_id",
     "select count(*) from (select order_id from int_order_payments group by 1 having count(*) > 1)"),
    ("unique fct_daily_revenue.revenue_date",
     "select count(*) from (select revenue_date from fct_daily_revenue group by 1 having count(*) > 1)"),
    ("not_null key columns",
     "select (select count(*) from stg_orders where order_id is null or customer_id is null)"
     " + (select count(*) from fct_daily_revenue where revenue_date is null or gross_revenue is null)"
     " + (select count(*) from dim_customer_lifetime_value where lifetime_value is null)"),
    ("relationships orders->customers",
     "select count(*) from stg_orders o left join stg_customers c"
     " on c.customer_id = o.customer_id where c.customer_id is null"),
    ("relationships orders->products",
     "select count(*) from stg_orders o left join stg_products p"
     " on p.product_id = o.product_id where p.product_id is null"),
    ("relationships payments->orders",
     "select count(*) from stg_payments p left join stg_orders o"
     " on o.order_id = p.order_id where o.order_id is null"),
    ("accepted_values order status",
     "select count(*) from stg_orders where status not in"
     " ('completed','cancelled','refunded','pending')"),
    ("accepted_values customer segment",
     "select count(*) from stg_customers where segment not in ('retail','premium')"),
    ("accepted_values payment status",
     "select count(*) from stg_payments where status not in ('success','refunded','failed')"),
    ("singular: no negative daily revenue",
     "select count(*) from fct_daily_revenue where gross_revenue < 0"),
    ("singular: payments match order totals",
     "select count(*) from int_order_payments where abs(order_total - paid_amount) > 0.01"),
]


def run_checks(conn):
    results = []
    for name, sql in CHECKS:
        failures = conn.execute(sql).fetchone()[0]
        results.append({"check": name, "failures": failures, "passed": failures == 0})
    return results


def incremental_batch(conn):
    """Second batch: 2 new completed orders on a new date, merged by revenue_date."""
    conn.executemany(
        "insert into raw_orders values (?,?,?,?,?,?,?)",
        [["O1019", "C002", "P001", "2026-12-23", "1", "129.99", "completed"],
         ["O1020", "C005", "P006", "2026-12-23", "2", "24.95", "completed"]],
    )
    conn.executemany(
        "insert into raw_payments values (?,?,?,?,?,?,?)",
        [["PAY1019", "O1019", "2026-12-23", "129.99", "card", "success", "2026-12-23 09:00:00"],
         ["PAY1020", "O1020", "2026-12-23", "49.90", "card", "success", "2026-12-23 10:00:00"]],
    )
    # Equivalent of dbt incremental merge on unique_key=revenue_date:
    # only dates newer than the current max are computed and upserted.
    conn.execute(
        """
        insert into fct_daily_revenue
        select order_date, count(distinct order_id), count(distinct customer_id),
               sum(quantity), round(sum(paid_amount), 2),
               round(sum(paid_amount) / count(distinct order_id), 2)
        from int_order_payments
        where order_date > (select max(revenue_date) from fct_daily_revenue)
        group by order_date
        on conflict(revenue_date) do update set
            order_count = excluded.order_count,
            customer_count = excluded.customer_count,
            units_sold = excluded.units_sold,
            gross_revenue = excluded.gross_revenue,
            avg_order_value = excluded.avg_order_value
        """
    )


def snapshot_change(conn):
    """SCD2 check-strategy equivalent: C002 moves city and upgrades segment."""
    conn.execute(
        "create table customers_snapshot (customer_id text, city text, segment text,"
        " dbt_valid_from text, dbt_valid_to text)"
    )
    conn.execute(
        "insert into customers_snapshot select customer_id, city, segment,"
        " '2026-12-18', null from stg_customers"
    )
    conn.execute(
        "update raw_customers set city = 'Boulder', segment = 'premium'"
        " where customer_id = 'C002'"
    )
    changed = conn.execute(
        """
        select count(*) from stg_customers c
        join customers_snapshot s on s.customer_id = c.customer_id and s.dbt_valid_to is null
        where c.city <> s.city or c.segment <> s.segment
        """
    ).fetchone()[0]
    conn.execute(
        """
        update customers_snapshot set dbt_valid_to = '2026-12-23'
        where dbt_valid_to is null and customer_id in (
            select c.customer_id from stg_customers c
            join customers_snapshot s on s.customer_id = c.customer_id
                and s.dbt_valid_to is null
            where c.city <> s.city or c.segment <> s.segment)
        """
    )
    conn.execute(
        """
        insert into customers_snapshot
        select c.customer_id, c.city, c.segment, '2026-12-23', null
        from stg_customers c
        where not exists (select 1 from customers_snapshot s
                          where s.customer_id = c.customer_id and s.dbt_valid_to is null)
        """
    )
    total = conn.execute("select count(*) from customers_snapshot").fetchone()[0]
    current = conn.execute(
        "select count(*) from customers_snapshot where dbt_valid_to is null"
    ).fetchone()[0]
    return {"changed_customers": changed, "snapshot_rows": total, "current_rows": current}


def main(write=True):
    conn = sqlite3.connect(":memory:")
    seed_counts = load_seeds(conn)
    build_models(conn)
    # fct_daily_revenue needs a PK for the upsert merge equivalent.
    conn.execute(
        "create unique index ux_fct_daily_revenue_date on fct_daily_revenue(revenue_date)"
    )
    checks = run_checks(conn)

    daily = [
        {"revenue_date": r[0], "order_count": r[1], "units_sold": r[2],
         "gross_revenue": round(r[3], 2)}
        for r in conn.execute(
            "select revenue_date, order_count, units_sold, gross_revenue"
            " from fct_daily_revenue order by revenue_date"
        )
    ]
    top_product = conn.execute(
        "select product_name, units_sold, gross_revenue from product_performance"
        " order by gross_revenue desc limit 1"
    ).fetchone()
    top_customer = conn.execute(
        "select customer_name, order_count, lifetime_value"
        " from dim_customer_lifetime_value order by lifetime_value desc limit 1"
    ).fetchone()
    totals = conn.execute(
        "select count(*), round(sum(paid_amount), 2), sum(quantity) from int_order_payments"
    ).fetchone()
    excluded = dict(conn.execute(
        "select status, count(*) from stg_orders where status <> 'completed' group by status"
    ).fetchall())
    deduped = seed_counts["raw_payments"] - conn.execute(
        "select count(*) from stg_payments").fetchone()[0]

    before_incremental = conn.execute(
        "select count(*), round(sum(gross_revenue), 2) from fct_daily_revenue"
    ).fetchone()
    incremental_batch(conn)
    after_incremental = conn.execute(
        "select count(*), round(sum(gross_revenue), 2) from fct_daily_revenue"
    ).fetchone()
    new_day = conn.execute(
        "select revenue_date, order_count, gross_revenue from fct_daily_revenue"
        " order by revenue_date desc limit 1"
    ).fetchone()
    snapshot = snapshot_change(conn)

    results = {
        "engine": "SQLite (local equivalent of the Snowflake dbt models; no live Snowflake run)",
        "seed_rows": seed_counts,
        "completed_orders": totals[0],
        "excluded_orders_by_status": excluded,
        "duplicate_payments_deduped": deduped,
        "units_sold": totals[2],
        "gross_revenue": round(totals[1], 2),
        "daily_revenue": daily,
        "top_product": {"product_name": top_product[0], "units_sold": top_product[1],
                        "gross_revenue": round(top_product[2], 2)},
        "top_customer": {"customer_name": top_customer[0], "order_count": top_customer[1],
                         "lifetime_value": round(top_customer[2], 2)},
        "data_quality_checks": checks,
        "checks_passed": sum(c["passed"] for c in checks),
        "checks_total": len(checks),
        "incremental": {
            "new_orders": 2,
            "new_revenue_date": new_day[0],
            "new_day_orders": new_day[1],
            "new_day_revenue": round(new_day[2], 2),
            "daily_rows_before": before_incremental[0],
            "daily_rows_after": after_incremental[0],
            "gross_revenue_before": round(before_incremental[1], 2),
            "gross_revenue_after": round(after_incremental[1], 2),
        },
        "snapshot": snapshot,
        "all_checks_passed": all(c["passed"] for c in checks),
    }
    if write:
        OUT_JSON.write_text(json.dumps(results, indent=2) + "\n")
        OUT_MD.write_text(render_md(results))
    print(json.dumps(results, indent=2))
    assert results["all_checks_passed"], "data-quality checks failed"
    return results


def render_md(r):
    lines = [
        "# Validation Results",
        "",
        "Local validation run on synthetic seed data. The dbt models target Snowflake;",
        "this run executed equivalent SQL logic in SQLite (Python standard library).",
        "**No live Snowflake account was used.**",
        "",
        "## Headline numbers",
        "",
        f"- Seed rows: customers {r['seed_rows']['raw_customers']}, "
        f"products {r['seed_rows']['raw_products']}, orders {r['seed_rows']['raw_orders']}, "
        f"payments {r['seed_rows']['raw_payments']}",
        f"- Completed orders in marts: {r['completed_orders']}",
        f"- Excluded orders: " + ", ".join(
            f"{k} {v}" for k, v in sorted(r["excluded_orders_by_status"].items())),
        f"- Duplicate payment rows deduped in staging: {r['duplicate_payments_deduped']}",
        f"- Units sold: {r['units_sold']}",
        f"- Gross revenue: {r['gross_revenue']:.2f}",
        f"- Top product: {r['top_product']['product_name']} "
        f"({r['top_product']['units_sold']} units, {r['top_product']['gross_revenue']:.2f})",
        f"- Top customer by lifetime value: {r['top_customer']['customer_name']} "
        f"({r['top_customer']['order_count']} orders, {r['top_customer']['lifetime_value']:.2f})",
        f"- Data-quality checks passed: {r['checks_passed']}/{r['checks_total']}",
        "",
        "## Daily revenue",
        "",
        "| Date | Orders | Units | Gross revenue |",
        "| --- | ---: | ---: | ---: |",
    ]
    for d in r["daily_revenue"]:
        lines.append(f"| {d['revenue_date']} | {d['order_count']} | {d['units_sold']} "
                     f"| {d['gross_revenue']:.2f} |")
    inc = r["incremental"]
    lines += [
        "",
        "## Incremental second batch",
        "",
        f"- Added {inc['new_orders']} completed orders for {inc['new_revenue_date']} "
        f"({inc['new_day_revenue']:.2f} revenue)",
        f"- fct_daily_revenue rows: {inc['daily_rows_before']} -> {inc['daily_rows_after']}",
        f"- Gross revenue: {inc['gross_revenue_before']:.2f} -> "
        f"{inc['gross_revenue_after']:.2f} (merge on revenue_date, no double count)",
        "",
        "## Snapshot (SCD2) change detection",
        "",
        f"- Customers changed (city/segment): {r['snapshot']['changed_customers']}",
        f"- Snapshot rows after change: {r['snapshot']['snapshot_rows']} "
        f"({r['snapshot']['current_rows']} current)",
        "",
        "## Data-quality checks (mirroring dbt schema + singular tests)",
        "",
    ]
    for c in r["data_quality_checks"]:
        mark = "PASS" if c["passed"] else "FAIL"
        lines.append(f"- [{mark}] {c['check']} (failures: {c['failures']})")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
