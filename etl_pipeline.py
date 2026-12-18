"""
Daily ticket sales ETL.

Extract   - pull one day of orders from two ticketing platforms
Transform - map both schemas onto one table and merge
Analyze   - compute totals and day-over-day change vs. the previous day
Load      - format a daily report and email it

Usage:
    python etl_pipeline.py                     # report for yesterday, send email
    python etl_pipeline.py --dry-run           # print the report only
    python etl_pipeline.py --date 2026-01-04   # report for a specific day
"""
import argparse
import os
import sys
from datetime import date, datetime, timedelta

import pandas as pd
import requests
from dotenv import load_dotenv

from email_sender import send_email

# Read settings (email account etc.) from a local .env file if present.
# Variables already set in the shell take precedence.
load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:5001")

# Each platform's endpoint and how its fields map onto the unified schema
PLATFORMS = {
    "Platform_A": {
        "path": "/api/platform_a/orders",
        "columns": {
            "order_id": "Order_ID",
            "purchase_time": "Time",
            "show_name": "Show",
            "qty": "Tickets",
            "total_price": "Revenue",
            "discount_type": "Discount",
        },
    },
    "Platform_B": {
        "path": "/api/platform_b/sales",
        "columns": {
            "trans_id": "Order_ID",
            "created_at": "Time",
            "event": "Show",
            "tickets_num": "Tickets",
            "pay_final": "Revenue",
            "promo": "Discount",
        },
    },
}
UNIFIED_COLUMNS = ["Order_ID", "Time", "Show", "Tickets", "Revenue", "Discount", "Source"]
HISTORY_PATH = "/api/history/daily_total"


# ==========================================
# 1. Extract
# ==========================================
def fetch_json(path, report_date):
    """GET an endpoint for one date. Returns parsed JSON, or None on failure."""
    url = f"{API_BASE_URL}{path}"
    params = {"date": report_date.isoformat()}
    try:
        response = requests.get(url, params=params, timeout=5)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as err:
        print(f"  ! Failed to fetch {url}: {err}", file=sys.stderr)
        return None


def extract(report_date):
    """Fetch every platform's orders. Returns ({source: orders}, [failed sources])."""
    raw, failed = {}, []
    for source, cfg in PLATFORMS.items():
        print(f"Fetching {source} orders for {report_date} ...")
        data = fetch_json(cfg["path"], report_date)
        if data is None:
            failed.append(source)
        else:
            print(f"  {len(data)} orders")
            raw[source] = data
    return raw, failed


# ===============================
# 2. Transform
# ===============================
def transform(raw):
    """Map each platform onto the unified schema and merge into one DataFrame.

    Fields not listed in the column mapping (e.g. customer phone numbers)
    are dropped, so no personal data reaches the report.
    """
    frames = []
    for source, records in raw.items():
        if not records:
            continue
        mapping = PLATFORMS[source]["columns"]
        df = pd.DataFrame(records).rename(columns=mapping)[list(mapping.values())]
        df["Source"] = source
        frames.append(df)

    if not frames:
        return pd.DataFrame(columns=UNIFIED_COLUMNS)

    merged = pd.concat(frames, ignore_index=True)
    # Platforms use different time formats ("2026-01-04 10:00:00" vs "2026/01/04 10:00:00")
    merged["Time"] = pd.to_datetime(merged["Time"], format="mixed")
    merged["Revenue"] = merged["Revenue"].astype(float)
    merged["Tickets"] = merged["Tickets"].astype(int)
    return merged[UNIFIED_COLUMNS]


# ====================
# 3. Analyze
# ====================
def pct_change(current, previous):
    """Percentage change, or None when there is no usable baseline."""
    if not previous:
        return None
    return (current - previous) / previous * 100


def compute_metrics(df, baseline):
    """Headline numbers and breakdowns for the report."""
    revenue = float(df["Revenue"].sum())
    orders = len(df)
    prev_revenue = baseline["total_revenue"] if baseline else None
    prev_orders = baseline["total_orders"] if baseline else None

    return {
        "revenue": revenue,
        "orders": orders,
        "tickets": int(df["Tickets"].sum()),
        "prev_revenue": prev_revenue,
        "prev_orders": prev_orders,
        "revenue_change_pct": pct_change(revenue, prev_revenue),
        "orders_change_pct": pct_change(orders, prev_orders),
        "by_show": df.groupby("Show")["Revenue"].sum().sort_values(ascending=False),
        "by_source": df.groupby("Source")["Revenue"].sum().sort_values(ascending=False),
    }


# ====================
# 4. Report
# ====================
def _money(value):
    return f"${value:,.2f}"


def _change(pct):
    return "n/a" if pct is None else f"{pct:+.1f}%"


def _share(value, total):
    return f"{value / total * 100:.1f}%" if total else "n/a"


def format_report(metrics, report_date, warnings=()):
    """Render the metrics as a plain-text report.

    One item per line ("Label: value (detail)") rather than aligned columns,
    so it stays readable in email clients that use proportional fonts.
    """
    prev_day = report_date - timedelta(days=1)
    total = metrics["revenue"]

    if metrics["prev_revenue"] is None:
        revenue_line = f"- Revenue: {_money(total)} (previous day: n/a)"
        orders_line = f"- Orders: {metrics['orders']:,} (previous day: n/a)"
    else:
        revenue_line = (
            f"- Revenue: {_money(total)} "
            f"({_change(metrics['revenue_change_pct'])} vs. {_money(metrics['prev_revenue'])})"
        )
        orders_line = (
            f"- Orders: {metrics['orders']:,} "
            f"({_change(metrics['orders_change_pct'])} vs. {metrics['prev_orders']:,})"
        )

    lines = [
        f"Daily Ticket Sales Report: {report_date:%a, %b %d, %Y}",
        f"Compared with {prev_day:%a, %b %d, %Y}",
    ]
    if warnings:
        lines += ["", "WARNINGS"] + [f"- {w}" for w in warnings]

    lines += [
        "",
        "SUMMARY",
        revenue_line,
        orders_line,
        f"- Tickets sold: {metrics['tickets']:,}",
        "",
        "REVENUE BY SHOW",
    ]
    lines += [
        f"- {show}: {_money(value)} ({_share(value, total)})"
        for show, value in metrics["by_show"].items()
    ]
    lines += ["", "REVENUE BY PLATFORM"]
    lines += [
        f"- {source.replace('_', ' ')}: {_money(value)} ({_share(value, total)})"
        for source, value in metrics["by_source"].items()
    ]
    lines += ["", "-- Generated automatically by the ticket sales pipeline."]
    return "\n".join(lines)


# ====================
# Main
# ====================
def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Build and email the daily ticket sales report.")
    parser.add_argument(
        "--date",
        type=date.fromisoformat,
        default=date.today() - timedelta(days=1),
        help="Sales day to report on, YYYY-MM-DD (default: yesterday)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the report without sending email",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    report_date = args.date

    raw, failed = extract(report_date)
    df = transform(raw)
    if df.empty:
        print("No sales data retrieved; report not generated.", file=sys.stderr)
        return 1

    print("Fetching previous-day baseline ...")
    baseline = fetch_json(HISTORY_PATH, report_date - timedelta(days=1))

    warnings = [f"{src} data unavailable; totals exclude it." for src in failed]
    if baseline is None:
        warnings.append("Previous-day baseline unavailable; changes not computed.")

    report = format_report(compute_metrics(df, baseline), report_date, warnings)
    print()
    print(report)

    if args.dry_run:
        print("\nDry run: email not sent.")
        return 0

    try:
        send_email(subject=f"Daily Ticket Sales Report - {report_date:%Y-%m-%d}", body=report)
    except Exception as err:  # report already printed; surface the email failure clearly
        print(f"\nEmail not sent: {err}", file=sys.stderr)
        return 1
    print("\nEmail sent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
