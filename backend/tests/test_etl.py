from pathlib import Path

import pandas as pd
import pytest

from app.etl.demo_generator import generate_demo_dataset
from app.etl.detector import detect_source_type, normalize_columns
from app.etl.extractor import ExtractionError, extract_dataframe, validate_file_extension
from app.etl.transformer import transform_retail_dataframe
from app.models.enums import DatasetSourceType


def test_column_normalization_and_deduplication():
    raw = ["Order ID", "Order Date!", "Unit-Price ($)", "Region", "Region"]
    assert normalize_columns(raw) == ["order_id", "order_date", "unit_price", "region", "region_1"]


def test_schema_detection_formats():
    assert (
        detect_source_type(
            ["store", "dayofweek", "date", "sales", "customers", "open", "promo"]
        )
        == DatasetSourceType.ROSSMANN
    )
    assert (
        detect_source_type(
            ["order_id", "customer_id", "order_purchase_timestamp", "product_id", "price", "freight_value"]
        )
        == DatasetSourceType.OLIST
    )
    assert (
        detect_source_type(["invoice_no", "order_date", "customer_id", "product_name", "qty", "unit_price"])
        == DatasetSourceType.GENERIC_RETAIL
    )


def test_extractor_validation_and_csv_read(tmp_path: Path):
    with pytest.raises(ExtractionError):
        validate_file_extension("data.json")

    csv_file = tmp_path / "sample.csv"
    csv_file.write_text(
        "order_id,order_date,unit_price,quantity\nO1,2026-01-10,25.50,2\n",
        encoding="utf-8",
    )
    df, fmt = extract_dataframe(csv_file)
    assert fmt == "csv"
    assert len(df) == 1


def test_transform_retail_cleaning_and_quality_report():
    raw_df = pd.DataFrame(
        [
            {"Order ID": "O-1", "Order Date": "2026-01-05", "Customer ID": "C1", "Region": "North America", "Product ID": "P1", "Category": "Tech", "Quantity": 2, "Unit Price": "$100.00", "Discount Rate": 10},
            # Exact duplicate row
            {"Order ID": "O-1", "Order Date": "2026-01-05", "Customer ID": "C1", "Region": "North America", "Product ID": "P1", "Category": "Tech", "Quantity": 2, "Unit Price": "$100.00", "Discount Rate": 10},
            # Missing region + missing cost -> imputed
            {"Order ID": "O-2", "Order Date": "2026-01-06", "Customer ID": "C2", "Region": None, "Product ID": "P2", "Category": "Home", "Quantity": 1, "Unit Price": "50", "Discount Rate": 0},
            # Invalid date -> dropped
            {"Order ID": "O-3", "Order Date": "not-a-date", "Customer ID": "C3", "Region": "Europe", "Product ID": "P1", "Category": "Tech", "Quantity": 1, "Unit Price": "50", "Discount Rate": 0},
            # Negative quantity -> dropped
            {"Order ID": "O-4", "Order Date": "2026-01-07", "Customer ID": "C4", "Region": "Europe", "Product ID": "P1", "Category": "Tech", "Quantity": -3, "Unit Price": "50", "Discount Rate": 0},
        ]
    )

    result = transform_retail_dataframe(raw_df)
    report = result.quality_report

    assert result.source_type == DatasetSourceType.GENERIC_RETAIL
    assert report.rows_extracted == 5
    assert report.duplicates_removed == 1
    assert report.rows_dropped == 2
    assert report.rows_valid == 2
    assert report.missing_imputed >= 1
    assert len(result.orders_df) == 2
    assert len(result.order_items_df) == 2

    # Check discount conversion (10% on 2 * 100 = 200 -> net 180)
    o1 = result.orders_df.loc[result.orders_df["external_order_id"] == "O-1"].iloc[0]
    assert float(o1["gross_revenue"]) == 200.0
    assert float(o1["discount_amount"]) == 20.0
    assert float(o1["net_revenue"]) == 180.0
    assert float(o1["profit"]) == pytest.approx(180.0 - 124.0, abs=0.01)


def test_transform_rossmann_dataset():
    raw_df = pd.DataFrame(
        [
            {"Store": 1, "DayOfWeek": 5, "Date": "2025-07-31", "Sales": 5263, "Customers": 555, "Open": 1, "Promo": 1, "StateHoliday": "0", "SchoolHoliday": 1},
            {"Store": 2, "DayOfWeek": 5, "Date": "2025-07-31", "Sales": 6064, "Customers": 625, "Open": 1, "Promo": 1, "StateHoliday": "0", "SchoolHoliday": 1},
            {"Store": 2, "DayOfWeek": 5, "Date": "2025-07-31", "Sales": 6064, "Customers": 625, "Open": 1, "Promo": 1, "StateHoliday": "0", "SchoolHoliday": 1},
        ]
    )
    result = transform_retail_dataframe(raw_df)
    assert result.source_type == DatasetSourceType.ROSSMANN
    assert result.quality_report.duplicates_removed == 1
    assert len(result.daily_store_metrics_df) == 2
    assert result.orders_df.empty


def test_demo_generator_is_deterministic_and_complete(tmp_path: Path):
    ds = generate_demo_dataset(
        seed=42,
        num_customers=80,
        num_products=20,
        num_months=6,
        orders_per_month_base=30,
        save_dir=tmp_path,
    )
    assert ds.source_type == DatasetSourceType.SYNTHETIC_DEMO
    assert len(ds.customers_df) == 80
    assert len(ds.products_df) == 20
    assert len(ds.orders_df) > 100
    assert len(ds.order_items_df) >= len(ds.orders_df)
    assert len(ds.expenses_df) == 6 * 5
    assert len(ds.inventory_snapshots_df) == 20 * 6
    assert ds.quality_report.anomalies_flagged >= 1
    assert (tmp_path / "demo_orders.csv").exists()
    assert (tmp_path / "demo_order_items.csv").exists()

    # Check determinism
    ds2 = generate_demo_dataset(
        seed=42,
        num_customers=80,
        num_products=20,
        num_months=6,
        orders_per_month_base=30,
    )
    assert float(ds.orders_df["net_revenue"].sum()) == pytest.approx(
        float(ds2.orders_df["net_revenue"].sum()), abs=0.01
    )
