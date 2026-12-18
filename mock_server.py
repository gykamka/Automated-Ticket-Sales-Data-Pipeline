"""
Mock ticketing platform APIs.

Simulates two upstream ticketing platforms (A and B) that return the same
kind of data with different field names and time formats, plus a history
endpoint that returns a daily summary used as the comparison baseline.

Every endpoint accepts an optional ?date=YYYY-MM-DD query parameter
(default: yesterday). Data is deterministic per (platform, date), so the
same date always returns the same orders.
"""
import hashlib
import os
import random
from datetime import date, datetime, timedelta

from flask import Flask, jsonify, request

app = Flask(__name__)

# ==================================================================
# Show schedule
# Each show runs on a weekly pattern (weekday -> start times).
# Mon=0 ... Sun=6; Monday is dark for every show.
# ==================================================================
WEEKLY_SCHEDULE = {
    "Chicago": {1: ["19:30"], 2: ["19:30"], 3: ["19:30"], 4: ["19:30"],
                5: ["14:00", "19:30"], 6: ["14:00", "19:30"]},
    "Cats": {2: ["19:30"], 3: ["19:30"], 4: ["19:30"],
             5: ["19:30"], 6: ["14:00", "19:30"]},
    "Friends": {3: ["20:00"], 4: ["20:00"], 5: ["20:00"]},
}

# Tickets go on sale this many days ahead and can be bought until curtain.
SALES_WINDOW_DAYS = 30


def performances_on(show_name, day):
    """Start times (datetime) of a show's performances on one day."""
    return [
        datetime.combine(day, datetime.strptime(t, "%H:%M").time())
        for t in WEEKLY_SCHEDULE[show_name].get(day.weekday(), [])
    ]


def pick_performance(rng, show_name, order_time):
    """
    Pick a performance that has not started yet at order_time, from today
    up to SALES_WINDOW_DAYS ahead. Nearer performances are more likely,
    and a same-day show can be bought right up to its start time.
    """
    candidates = [
        perf
        for offset in range(SALES_WINDOW_DAYS + 1)
        for perf in performances_on(show_name, order_time.date() + timedelta(days=offset))
        if perf > order_time
    ]
    weights = [1 / (1 + (perf.date() - order_time.date()).days) for perf in candidates]
    return rng.choices(candidates, weights=weights)[0]


UNIT_PRICES = [49, 89, 129, 199]
DISCOUNT_TYPES = ["no discount", "buy 1 get 1 free", "$20 off", "second ticket half price"]
AREA_CODES = ["212", "312", "415", "617", "773"]


# ================
# Pricing
# ================
def calculate_price(qty, unit_price, discount_type):
    """Return the amount actually paid for an order after its discount."""
    total = qty * unit_price
    if discount_type == "buy 1 get 1 free":
        free_items = qty // 2
        total = (qty - free_items) * unit_price
    elif discount_type == "$20 off":
        if total > 20:
            total -= 20
    elif discount_type == "second ticket half price":
        pairs = qty // 2
        total -= pairs * (unit_price * 0.5)
    return total


# ==========================================
# Deterministic random number generator
# ==========================================
def make_rng(platform_name, date_str):
    """
    Seeded by platform + date, so the same platform and date always
    produce exactly the same sequence of orders.
    """
    seed_str = f"{platform_name}|{date_str}"  # e.g. "A|2026-01-04"
    seed_int = int(hashlib.md5(seed_str.encode()).hexdigest()[:8], 16)
    return random.Random(seed_int)


# ==================================================
# Generate one day of orders for a platform
# ==================================================
def generate_data(platform_name, target_date):
    """
    platform_name: 'A' or 'B'
    target_date:   datetime.date of the sales day
    """
    rng = make_rng(platform_name, target_date.strftime("%Y-%m-%d"))

    data = []
    num_orders = rng.randint(30, 50)
    day_start = datetime.combine(target_date, datetime.min.time())

    for _ in range(num_orders):
        # A random purchase time within the sales day
        order_time = day_start + timedelta(seconds=rng.randint(0, 86399))

        show_name = rng.choice(list(WEEKLY_SCHEDULE.keys()))
        show_time = pick_performance(rng, show_name, order_time).strftime("%Y-%m-%d %H:%M:%S")

        unit_price = rng.choice(UNIT_PRICES)
        qty = rng.randint(1, 8)
        discount_type = rng.choice(DISCOUNT_TYPES)
        final_price = calculate_price(qty, unit_price, discount_type)

        # Fictional US number (555-01xx is reserved for fiction)
        area_code, line = rng.choice(AREA_CODES), rng.randint(100, 199)

        if platform_name == "A":
            item = {
                "order_id": f"A-{rng.randint(1000, 9999)}",
                "purchase_time": order_time.strftime("%Y-%m-%d %H:%M:%S"),
                "show_name": show_name,
                "show_time": show_time,
                "qty": qty,
                "unit_price": unit_price,
                "discount_type": discount_type,
                "total_price": final_price,
                "customer_mobile": f"({area_code}) 555-0{line}",
            }
        else:  # Platform B: different field names and time format
            item = {
                "trans_id": f"B-{rng.randint(10000, 99999)}",
                "created_at": order_time.strftime("%Y/%m/%d %H:%M:%S"),
                "event": show_name,
                "show_date": show_time,
                "tickets_num": qty,
                "unit_cost": unit_price,
                "promo": discount_type,
                "pay_final": final_price,
                "user_phone": f"{area_code}-555-0{line}",
            }
        data.append(item)
    return data


def daily_summary(target_date):
    """Total revenue and order count across both platforms for one day."""
    data_a = generate_data("A", target_date)
    data_b = generate_data("B", target_date)
    return {
        "date": target_date.strftime("%Y-%m-%d"),
        "total_revenue": sum(x["total_price"] for x in data_a)
        + sum(x["pay_final"] for x in data_b),
        "total_orders": len(data_a) + len(data_b),
    }


# ============
# Helpers
# ============
def requested_date():
    """Read ?date=YYYY-MM-DD from the query string; default to yesterday."""
    raw = request.args.get("date")
    if raw is None:
        return date.today() - timedelta(days=1)
    return datetime.strptime(raw, "%Y-%m-%d").date()


@app.errorhandler(ValueError)
def bad_date(err):
    return jsonify({"error": f"Invalid date, expected YYYY-MM-DD: {err}"}), 400


# ============
# API routes
# ============
@app.route("/", methods=["GET"])
def home():
    return "<h1>Mock Server Ready!</h1><p>Running on port 5001</p>"


# Order details for one sales day
@app.route("/api/platform_a/orders", methods=["GET"])
def get_platform_a_orders():
    return jsonify(generate_data("A", requested_date()))


@app.route("/api/platform_b/sales", methods=["GET"])
def get_platform_b_sales():
    return jsonify(generate_data("B", requested_date()))


# Daily summary used as the comparison baseline
@app.route("/api/history/daily_total", methods=["GET"])
def get_daily_total():
    return jsonify(daily_summary(requested_date()))


if __name__ == "__main__":
    app.run(port=5001, debug=os.getenv("FLASK_DEBUG") == "1")
