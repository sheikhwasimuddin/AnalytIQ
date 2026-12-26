from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from app.etl.types import QualityIssue, QualityReport, TransformedDataset
from app.models.enums import DatasetSourceType, OrderStatus, QualitySeverity

REGIONS = [
    ("North America", "New York", "NY", 0.30),
    ("North America", "San Francisco", "CA", 0.14),
    ("Europe", "London", "LN", 0.18),
    ("Europe", "Berlin", "BE", 0.10),
    ("Asia-Pacific", "Singapore", "SG", 0.12),
    ("Asia-Pacific", "Sydney", "NSW", 0.08),
    ("Latin America", "Sao Paulo", "SP", 0.08),
]

CATEGORIES = {
    "Electronics": (["Laptops", "Audio", "Wearables", "Accessories"], (85.0, 920.0), (0.58, 0.72)),
    "Home & Office": (["Furniture", "Lighting", "Ergonomics"], (45.0, 480.0), (0.50, 0.65)),
    "Apparel": (["Outerwear", "Footwear", "Activewear"], (28.0, 195.0), (0.40, 0.56)),
    "Health & Beauty": (["Skincare", "Wellness", "Grooming"], (18.0, 120.0), (0.34, 0.50)),
    "Sports & Outdoors": (["Fitness", "Camping", "Cycling"], (35.0, 390.0), (0.48, 0.63)),
    "Books & Media": (["Business", "Tech", "Design"], (16.0, 68.0), (0.42, 0.58)),
}

CHANNELS = ["Online", "Mobile App", "Enterprise Direct", "Partner Marketplace"]
CHANNEL_PROBS = [0.46, 0.28, 0.14, 0.12]
PAYMENT_METHODS = ["Credit Card", "Bank Transfer", "PayPal", "Debit Card"]
PAYMENT_PROBS = [0.54, 0.18, 0.17, 0.11]
SEGMENTS = ["Consumer", "Small Business", "Enterprise"]
SEGMENT_PROBS = [0.62, 0.24, 0.14]

FIRST_NAMES = [
    "Aarav", "Maya", "Liam", "Sofia", "Noah", "Chloe", "Lucas", "Priya",
    "Ethan", "Elena", "Mateo", "Hana", "Oliver", "Zara", "Daniel", "Amira",
]
LAST_NAMES = [
    "Patel", "Chen", "Smith", "Silva", "Mueller", "Kim", "Garcia", "Khan",
    "Brown", "Tanaka", "Rossi", "Lopez", "Singh", "Martin", "Taylor", "Ali",
]

EXPENSE_CATEGORIES = [
    ("Marketing & Ads", 0.30),
    ("Cloud & Infrastructure", 0.16),
    ("Salaries & Operations", 0.34),
    ("Logistics & Warehousing", 0.14),
    ("Software & Tooling", 0.06),
]


def _month_start(year: int, month: int) -> date:
    return date(year, month, 1)


def _add_months(base: date, months: int) -> date:
    total = (base.month - 1) + months
    year = base.year + total // 12
    month = total % 12 + 1
    return date(year, month, 1)


def generate_demo_dataset(
    seed: int = 42,
    num_customers: int = 600,
    num_products: int = 80,
    num_months: int = 24,
    orders_per_month_base: int = 160,
    save_dir: Path | None = None,
) -> TransformedDataset:
    """Generate a deterministic, realistic synthetic retail e-commerce dataset.

    All records are explicitly flagged as demo data (DatasetSourceType.SYNTHETIC_DEMO).
    Includes seasonality, YoY growth, customer churn patterns, low-stock items,
    operating expenses, inventory snapshots, and injected sales anomalies.
    """
    rng = np.random.default_rng(seed)

    end_ref = date.today().replace(day=1) - timedelta(days=1)
    start_month = _add_months(end_ref.replace(day=1), -(num_months - 1))

    # 1. Customers
    customers_rows = []
    region_probs = np.array([r[3] for r in REGIONS])
    region_probs = region_probs / region_probs.sum()

    for idx in range(num_customers):
        r_idx = int(rng.choice(len(REGIONS), p=region_probs))
        region, city, state, _ = REGIONS[r_idx]
        signup_offset_days = int(rng.integers(0, max(1, (num_months - 2) * 28)))
        signup_date = start_month + timedelta(days=signup_offset_days)
        churned = bool(rng.random() < 0.24)
        first = str(rng.choice(FIRST_NAMES))
        last = str(rng.choice(LAST_NAMES))
        customers_rows.append(
            {
                "external_customer_id": f"CUST-{idx + 1:05d}",
                "full_name": f"{first} {last}",
                "email": f"{first.lower()}.{last.lower()}.{idx + 1}@demo.analytiq.local",
                "segment": str(rng.choice(SEGMENTS, p=SEGMENT_PROBS)),
                "city": city,
                "state": state,
                "region": region,
                "signup_date": signup_date,
                "is_churned_ground_truth": churned,
            }
        )
    customers_df = pd.DataFrame(customers_rows)

    # 2. Products
    cat_names = list(CATEGORIES.keys())
    products_rows = []
    for idx in range(num_products):
        cat = cat_names[idx % len(cat_names)]
        subcats, price_range, cost_ratio_range = CATEGORIES[cat]
        subcat = str(rng.choice(subcats))
        price = round(float(rng.uniform(*price_range)), 2)
        cost_ratio = float(rng.uniform(*cost_ratio_range))
        cost = round(price * cost_ratio, 2)
        reorder = int(rng.integers(12, 35))
        # Intentionally make ~18% of products low-stock for Inventory Intelligence
        if rng.random() < 0.18:
            stock = int(rng.integers(0, max(1, reorder - 1)))
        else:
            stock = int(rng.integers(reorder + 5, reorder * 5))
        products_rows.append(
            {
                "external_product_id": f"PROD-{idx + 1:04d}",
                "sku": f"AQ-{cat[:3].upper()}-{idx + 1:04d}",
                "product_name": f"{subcat} Pro Series {idx + 1}",
                "category": cat,
                "subcategory": subcat,
                "unit_price": price,
                "unit_cost": cost,
                "stock_quantity": stock,
                "reorder_level": reorder,
                "supplier_lead_days": int(rng.integers(3, 18)),
            }
        )
    products_df = pd.DataFrame(products_rows)

    # Customer activity weights (Pareto-like repeat buyers)
    cust_weights = rng.lognormal(mean=0.0, sigma=0.75, size=num_customers)
    prod_weights = rng.lognormal(mean=0.0, sigma=0.55, size=num_products)
    prod_weights = prod_weights / prod_weights.sum()

    # 3. Orders & Line Items
    orders_rows = []
    items_rows = []
    order_seq = 1
    anomaly_count = 0

    for m_idx in range(num_months):
        m_start = _add_months(start_month, m_idx)
        next_m = _add_months(m_start, 1)
        days_in_month = (next_m - m_start).days

        # Seasonality + YoY growth (strong Q4 Nov/Dec, mild dip Jan/Feb)
        month_num = m_start.month
        seasonal_factor = {
            1: 0.84, 2: 0.86, 3: 0.96, 4: 0.98, 5: 1.02, 6: 1.05,
            7: 1.00, 8: 0.99, 9: 1.06, 10: 1.12, 11: 1.32, 12: 1.40,
        }[month_num]
        growth_factor = 1.0 + (m_idx / max(1, num_months - 1)) * 0.28
        month_orders = int(
            max(40, round(orders_per_month_base * seasonal_factor * growth_factor * rng.normal(1.0, 0.06)))
        )

        # Eligible customers (signed up before end of month; churned customers stop buying in last 4 months)
        eligible_mask = customers_df["signup_date"] <= (m_start + timedelta(days=days_in_month - 1))
        if m_idx >= num_months - 4:
            eligible_mask &= ~customers_df["is_churned_ground_truth"]
        eligible_indices = np.where(eligible_mask.to_numpy())[0]
        if len(eligible_indices) == 0:
            eligible_indices = np.arange(min(20, num_customers))

        e_weights = cust_weights[eligible_indices]
        e_weights = e_weights / e_weights.sum()

        # Inject 2 synthetic anomaly spikes in recent months
        is_spike_month = m_idx in (max(1, num_months - 8), max(2, num_months - 3))

        for o_i in range(month_orders):
            c_idx = int(rng.choice(eligible_indices, p=e_weights))
            cust = customers_df.iloc[c_idx]
            day = int(rng.integers(1, days_in_month + 1))
            o_date = m_start.replace(day=day)
            hour = int(rng.integers(8, 22))
            minute = int(rng.integers(0, 60))
            o_ts = datetime(o_date.year, o_date.month, o_date.day, hour, minute, tzinfo=timezone.utc)
            order_id = f"ORD-{o_date.year}{o_date.month:02d}-{order_seq:06d}"
            order_seq += 1

            status = str(
                rng.choice(
                    [
                        OrderStatus.DELIVERED.value,
                        OrderStatus.SHIPPED.value,
                        OrderStatus.PROCESSING.value,
                        OrderStatus.CANCELLED.value,
                        OrderStatus.RETURNED.value,
                    ],
                    p=[0.84, 0.06, 0.04, 0.04, 0.02],
                )
            )
            channel = str(rng.choice(CHANNELS, p=CHANNEL_PROBS))
            payment = str(rng.choice(PAYMENT_METHODS, p=PAYMENT_PROBS))

            n_lines = int(rng.choice([1, 2, 3, 4], p=[0.42, 0.34, 0.17, 0.07]))
            chosen_prods = rng.choice(num_products, size=n_lines, replace=False, p=prod_weights)

            inject_anomaly = is_spike_month and (o_i == 0 or o_i == 1)
            gross_sum = disc_sum = rev_sum = cost_sum = profit_sum = 0.0

            for p_idx in chosen_prods:
                prod = products_df.iloc[int(p_idx)]
                qty = int(rng.choice([1, 2, 3, 4, 5], p=[0.50, 0.27, 0.13, 0.06, 0.04]))
                if inject_anomaly:
                    qty = int(rng.integers(14, 24))
                unit_price = float(prod["unit_price"])
                unit_cost = float(prod["unit_cost"])
                disc_rate = float(rng.choice([0.0, 0.05, 0.10, 0.15, 0.20], p=[0.55, 0.18, 0.14, 0.09, 0.04]))

                line_gross = round(qty * unit_price, 2)
                line_disc = round(line_gross * disc_rate, 2)
                line_rev = round(line_gross - line_disc, 2)
                line_cost = round(qty * unit_cost, 2)
                line_profit = round(line_rev - line_cost, 2)

                gross_sum += line_gross
                disc_sum += line_disc
                rev_sum += line_rev
                cost_sum += line_cost
                profit_sum += line_profit

                items_rows.append(
                    {
                        "external_order_id": order_id,
                        "external_product_id": prod["external_product_id"],
                        "quantity": qty,
                        "unit_price": unit_price,
                        "unit_cost": unit_cost,
                        "discount_rate": disc_rate,
                        "line_gross": line_gross,
                        "line_discount": line_disc,
                        "line_revenue": line_rev,
                        "line_cost": line_cost,
                        "line_profit": line_profit,
                    }
                )

            shipping = round(0.0 if rev_sum >= 150 else float(rng.uniform(5.99, 18.99)), 2)
            if inject_anomaly:
                anomaly_count += 1

            orders_rows.append(
                {
                    "external_order_id": order_id,
                    "external_customer_id": cust["external_customer_id"],
                    "order_date": o_date,
                    "order_timestamp": o_ts,
                    "status": status,
                    "region": cust["region"],
                    "city": cust["city"],
                    "state": cust["state"],
                    "channel": channel,
                    "payment_method": payment,
                    "gross_revenue": round(gross_sum, 2),
                    "discount_amount": round(disc_sum, 2),
                    "shipping_cost": shipping,
                    "net_revenue": round(rev_sum, 2),
                    "total_cost": round(cost_sum, 2),
                    "profit": round(profit_sum, 2),
                    "is_anomaly_flag": bool(inject_anomaly),
                }
            )

    orders_df = pd.DataFrame(orders_rows)
    order_items_df = pd.DataFrame(items_rows)

    # 4. Operating Expenses (monthly by category, scaled to ~22-27% of monthly gross revenue)
    orders_df["_ym"] = orders_df["order_date"].apply(lambda d: _month_start(d.year, d.month))
    monthly_rev = orders_df.groupby("_ym")["net_revenue"].sum()
    expenses_rows = []
    for ym, rev in monthly_rev.items():
        opex_total = float(rev) * float(rng.uniform(0.20, 0.28))
        for exp_cat, share in EXPENSE_CATEGORIES:
            amount = round(opex_total * share * float(rng.normal(1.0, 0.05)), 2)
            expenses_rows.append(
                {
                    "expense_date": ym,
                    "category": exp_cat,
                    "region": "Corporate",
                    "amount": max(500.0, amount),
                    "description": f"Monthly {exp_cat.lower()} operating expense (synthetic demo)",
                }
            )
    orders_df = orders_df.drop(columns=["_ym"])
    expenses_df = pd.DataFrame(expenses_rows)

    # 5. Inventory Snapshots (last 6 months per product)
    snap_months = [_add_months(start_month, m) for m in range(max(0, num_months - 6), num_months)]
    order_dates_map = orders_df.set_index("external_order_id")["order_date"].to_dict()
    items_with_ym = order_items_df.copy()
    items_with_ym["_ym"] = items_with_ym["external_order_id"].map(order_dates_map).apply(
        lambda d: _month_start(d.year, d.month)
    )
    sold_lookup = (
        items_with_ym.groupby(["external_product_id", "_ym"])["quantity"].sum().to_dict()
    )

    snapshot_rows = []
    for _, prod in products_df.iterrows():
        pid = prod["external_product_id"]
        running_stock = int(prod["stock_quantity"])
        for ym in reversed(snap_months):
            sold = int(sold_lookup.get((pid, ym), 0))
            received = int(max(0, sold + rng.integers(-8, 16)))
            snapshot_rows.append(
                {
                    "external_product_id": pid,
                    "snapshot_date": ym,
                    "stock_on_hand": max(0, running_stock),
                    "units_sold_period": sold,
                    "units_received_period": received,
                }
            )
            running_stock = max(0, running_stock + sold - received)
    inventory_snapshots_df = pd.DataFrame(snapshot_rows)

    # Optionally save flat CSV snapshot for portfolio transparency
    if save_dir is not None:
        save_dir.mkdir(parents=True, exist_ok=True)
        customers_df.to_csv(save_dir / "demo_customers.csv", index=False)
        products_df.to_csv(save_dir / "demo_products.csv", index=False)
        orders_df.to_csv(save_dir / "demo_orders.csv", index=False)
        order_items_df.to_csv(save_dir / "demo_order_items.csv", index=False)
        expenses_df.to_csv(save_dir / "demo_expenses.csv", index=False)
        inventory_snapshots_df.to_csv(save_dir / "demo_inventory_snapshots.csv", index=False)

    report = QualityReport(
        source_type=DatasetSourceType.SYNTHETIC_DEMO,
        rows_extracted=len(order_items_df),
        rows_valid=len(order_items_df),
        rows_dropped=0,
        duplicates_removed=0,
        missing_imputed=0,
        anomalies_flagged=anomaly_count,
        detected_columns=list(order_items_df.columns),
        issues=[
            QualityIssue(
                severity=QualitySeverity.INFO,
                rule_name="synthetic_demo_dataset",
                affected_rows=len(order_items_df),
                message=(
                    f"Generated synthetic retail demo dataset (seed={seed}) with "
                    f"{len(customers_df)} customers, {len(products_df)} products, "
                    f"{len(orders_df)} orders, {len(order_items_df)} line items, "
                    f"and {anomaly_count} injected anomaly orders."
                ),
            )
        ],
    )

    return TransformedDataset(
        source_type=DatasetSourceType.SYNTHETIC_DEMO,
        quality_report=report,
        date_range_start=orders_df["order_date"].min(),
        date_range_end=orders_df["order_date"].max(),
        customers_df=customers_df,
        products_df=products_df,
        orders_df=orders_df,
        order_items_df=order_items_df,
        expenses_df=expenses_df,
        inventory_snapshots_df=inventory_snapshots_df,
    )
