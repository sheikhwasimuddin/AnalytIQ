import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.models.ml_reports import ReportExport
from app.services.common import get_dataset_or_404
from app.services.customer_service import list_customer_rfm
from app.services.executive_sales_service import (
    get_executive_summary,
    get_sales_overview,
    list_sales_orders,
)
from app.services.financial_inventory_service import (
    get_financial_summary,
    get_inventory_summary,
    list_inventory_products,
)

REPORTS_DIR = Path("/app/data/reports") if Path("/app/data").exists() else Path("../data/reports").resolve()

INK_HEX = colors.HexColor("#101114")
SCI_HEX = colors.HexColor("#004CFF")
PAPER_HEX = colors.HexColor("#F7F8FA")
GRID_HEX = colors.HexColor("#DDE1E8")


def _collect_tabular_data(
    db: Session,
    dataset_id: uuid.UUID,
    report_type: str,
    start_date: date | None,
    end_date: date | None,
    region: str | None,
) -> dict[str, pd.DataFrame]:
    if report_type == "sales_orders":
        res = list_sales_orders(
            db, dataset_id, start_date=start_date, end_date=end_date, region=region, page=1, page_size=5000
        )
        return {
            "Orders": pd.DataFrame([r.model_dump() for r in res.items])
        }

    if report_type == "customer_rfm":
        res = list_customer_rfm(db, dataset_id, region=region, page=1, page_size=5000)
        return {
            "Customer_RFM": pd.DataFrame([r.model_dump() for r in res.items])
        }

    if report_type == "inventory_status":
        res = list_inventory_products(db, dataset_id, page=1, page_size=5000)
        return {
            "Inventory": pd.DataFrame([r.model_dump() for r in res.items])
        }

    # executive_summary (rich multi-sheet workbook!)
    exec_data = get_executive_summary(db, dataset_id, start_date=start_date, end_date=end_date, region=region)
    sales_data = get_sales_overview(db, dataset_id, start_date=start_date, end_date=end_date, region=region, top_n=10)
    fin_data = get_financial_summary(db, dataset_id, start_date=start_date, end_date=end_date, region=region)

    kpi_df = pd.DataFrame(
        [
            {"Metric": "Net Revenue", "Current": exec_data.total_revenue.current, "Previous": exec_data.total_revenue.previous, "Change %": exec_data.total_revenue.change_pct},
            {"Metric": "Gross Profit", "Current": exec_data.total_profit.current, "Previous": exec_data.total_profit.previous, "Change %": exec_data.total_profit.change_pct},
            {"Metric": "Gross Margin %", "Current": exec_data.profit_margin_pct.current, "Previous": exec_data.profit_margin_pct.previous, "Change %": exec_data.profit_margin_pct.change_pct},
            {"Metric": "Operating Expenses", "Current": fin_data.operating_expenses, "Previous": None, "Change %": None},
            {"Metric": "Net Profit", "Current": fin_data.net_profit, "Previous": None, "Change %": None},
            {"Metric": "Net Margin %", "Current": fin_data.net_margin_pct, "Previous": None, "Change %": None},
            {"Metric": "Total Orders", "Current": exec_data.total_orders.current, "Previous": exec_data.total_orders.previous, "Change %": exec_data.total_orders.change_pct},
            {"Metric": "Unique Customers", "Current": exec_data.unique_customers.current, "Previous": exec_data.unique_customers.previous, "Change %": exec_data.unique_customers.change_pct},
            {"Metric": "Average Order Value", "Current": exec_data.average_order_value.current, "Previous": exec_data.average_order_value.previous, "Change %": exec_data.average_order_value.change_pct},
        ]
    )
    return {
        "Executive_KPIs": kpi_df,
        "Monthly_Trend": pd.DataFrame([p.model_dump() for p in exec_data.revenue_trend]),
        "Regional_Performance": pd.DataFrame([r.model_dump() for r in exec_data.regional_performance]),
        "Category_Performance": pd.DataFrame([c.model_dump() for c in exec_data.category_performance]),
        "Top_Products": pd.DataFrame([p.model_dump() for p in sales_data.top_products]),
    }


def _write_excel(sheets: dict[str, pd.DataFrame], output_path: Path) -> None:
    header_fill = PatternFill(start_color="101114", end_color="101114", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, name="Calibri", size=10)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            safe_name = sheet_name[:31]
            df.to_excel(writer, sheet_name=safe_name, index=False)
            ws = writer.sheets[safe_name]
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
            for col_cells in ws.columns:
                max_len = max((len(str(c.value)) if c.value is not None else 0 for c in col_cells), default=10)
                col_letter = col_cells[0].column_letter
                ws.column_dimensions[col_letter].width = min(42, max(12, max_len + 3))


def _styled_table(data: list[list[Any]], col_widths: list[float] | None = None) -> Table:
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), INK_HEX),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 8.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PAPER_HEX]),
                ("GRID", (0, 0), (-1, -1), 0.6, GRID_HEX),
                ("BOX", (0, 0), (-1, -1), 1.2, INK_HEX),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return t


def _write_pdf_executive_report(
    db: Session,
    dataset_id: uuid.UUID,
    start_date: date | None,
    end_date: date | None,
    region: str | None,
    output_path: Path,
) -> None:
    dataset = get_dataset_or_404(db, dataset_id)
    exec_data = get_executive_summary(db, dataset_id, start_date=start_date, end_date=end_date, region=region)
    sales_data = get_sales_overview(db, dataset_id, start_date=start_date, end_date=end_date, region=region, top_n=5)
    fin_data = get_financial_summary(db, dataset_id, start_date=start_date, end_date=end_date, region=region)
    inv_data = get_inventory_summary(db, dataset_id)

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "AQTitle", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=18, textColor=colors.white, spaceAfter=2
    )
    sub_style = ParagraphStyle(
        "AQSub", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#DDE1E8")
    )
    h2_style = ParagraphStyle(
        "AQH2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=11, textColor=INK_HEX, spaceBefore=12, spaceAfter=6
    )
    meta_style = ParagraphStyle(
        "AQMeta", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#3A3D45"), leading=12
    )

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
    )
    story: list[Any] = []

    # Brand Banner
    origin_label = "SYNTHETIC DEMO DATASET (is_demo=true)" if dataset.is_demo else "USER-UPLOADED DATASET (REAL DATA)"
    banner = Table(
        [
            [
                Paragraph("TADBEERIQ // EXECUTIVE INTELLIGENCE REPORT", title_style),
                Paragraph(origin_label, ParagraphStyle("Tag", fontName="Helvetica-Bold", fontSize=7.5, textColor=colors.white, alignment=2)),
            ],
            [
                Paragraph(
                    f"Dataset: {dataset.name} &nbsp;|&nbsp; Period: {exec_data.meta.start_date} to {exec_data.meta.end_date}"
                    + (f" &nbsp;|&nbsp; Region: {region}" if region else ""),
                    sub_style,
                ),
                Paragraph(datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), ParagraphStyle("DateR", fontName="Helvetica", fontSize=7.5, textColor=colors.white, alignment=2)),
            ],
        ],
        colWidths=[5.1 * inch, 2.3 * inch],
    )
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), INK_HEX),
                ("LINEBELOW", (0, -1), (-1, -1), 4, SCI_HEX),
                ("TOPPADDING", (0, 0), (-1, 0), 12),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "All metrics in this document are queried directly from PostgreSQL 16 without hardcoded figures. "
            "Cancelled orders are excluded from revenue, profit, and margin aggregations.",
            meta_style,
        )
    )

    # 01 Executive KPIs & P&L
    story.append(Paragraph("01 // EXECUTIVE KPI &amp; P&amp;L SUMMARY", h2_style))
    kpi_rows = [
        ["Metric", "Current Value", "Previous Period", "Change %"],
        ["Net Revenue", f"${exec_data.total_revenue.current:,.2f}", f"${exec_data.total_revenue.previous:,.2f}", f"{exec_data.total_revenue.change_pct:+.1f}%" if exec_data.total_revenue.change_pct is not None else "—"],
        ["Gross Profit", f"${exec_data.total_profit.current:,.2f}", f"${exec_data.total_profit.previous:,.2f}", f"{exec_data.total_profit.change_pct:+.1f}%" if exec_data.total_profit.change_pct is not None else "—"],
        ["Gross Margin", f"{exec_data.profit_margin_pct.current:.2f}%", f"{exec_data.profit_margin_pct.previous:.2f}%", "—"],
        ["Operating Expenses", f"${fin_data.operating_expenses:,.2f}", "—", "—"],
        ["Net Profit", f"${fin_data.net_profit:,.2f}", "—", f"{fin_data.net_margin_pct:.2f}% margin"],
        ["Orders (Non-Cancelled)", f"{int(exec_data.total_orders.current):,}", f"{int(exec_data.total_orders.previous):,}", f"{exec_data.total_orders.change_pct:+.1f}%" if exec_data.total_orders.change_pct is not None else "—"],
        ["Active Buying Customers", f"{int(exec_data.unique_customers.current):,}", f"{int(exec_data.unique_customers.previous):,}", "—"],
        ["Average Order Value", f"${exec_data.average_order_value.current:,.2f}", f"${exec_data.average_order_value.previous:,.2f}", f"{exec_data.average_order_value.change_pct:+.1f}%" if exec_data.average_order_value.change_pct is not None else "—"],
    ]
    story.append(_styled_table(kpi_rows, [2.4 * inch, 1.8 * inch, 1.8 * inch, 1.4 * inch]))

    # 02 Regional Performance
    story.append(Paragraph("02 // REGIONAL PERFORMANCE", h2_style))
    reg_rows = [["Region", "Orders", "Revenue", "Gross Profit", "Margin", "Share"]]
    for r in exec_data.regional_performance:
        reg_rows.append([r.name, f"{r.orders:,}", f"${r.revenue:,.2f}", f"${r.profit:,.2f}", f"{r.profit_margin_pct:.1f}%", f"{r.revenue_share_pct:.1f}%"])
    story.append(_styled_table(reg_rows, [1.8 * inch, 0.9 * inch, 1.45 * inch, 1.45 * inch, 0.9 * inch, 0.9 * inch]))

    # 03 Category Profitability
    story.append(Paragraph("03 // CATEGORY PROFITABILITY", h2_style))
    cat_rows = [["Category", "Units", "Revenue", "Gross Profit", "Margin", "Share"]]
    for c in exec_data.category_performance:
        cat_rows.append([c.name, f"{c.units_sold or 0:,}", f"${c.revenue:,.2f}", f"${c.profit:,.2f}", f"{c.profit_margin_pct:.1f}%", f"{c.revenue_share_pct:.1f}%"])
    story.append(_styled_table(cat_rows, [1.8 * inch, 0.9 * inch, 1.45 * inch, 1.45 * inch, 0.9 * inch, 0.9 * inch]))

    # 04 Top 5 Products
    story.append(Paragraph("04 // TOP 5 PERFORMING PRODUCTS", h2_style))
    prod_rows = [["Product", "Category", "Units", "Revenue", "Profit", "Margin"]]
    for p in sales_data.top_products:
        prod_rows.append([p.product_name, p.category, f"{p.units_sold:,}", f"${p.revenue:,.2f}", f"${p.profit:,.2f}", f"{p.profit_margin_pct:.1f}%"])
    story.append(_styled_table(prod_rows, [2.1 * inch, 1.3 * inch, 0.7 * inch, 1.2 * inch, 1.2 * inch, 0.9 * inch]))

    # 05 Inventory Summary
    story.append(Paragraph("05 // INVENTORY HEALTH SNAPSHOT", h2_style))
    inv_rows = [
        ["Total SKUs", "Units on Hand", "Inventory Value", "Low Stock", "Out of Stock", "Avg Turnover"],
        [
            str(inv_data.total_skus),
            f"{inv_data.total_units_on_hand:,}",
            f"${inv_data.total_inventory_value:,.2f}",
            str(inv_data.low_stock_count),
            str(inv_data.out_of_stock_count),
            f"{inv_data.avg_turnover_annualized:.2f}x/yr",
        ],
    ]
    story.append(_styled_table(inv_rows, [1.0 * inch, 1.2 * inch, 1.6 * inch, 1.1 * inch, 1.1 * inch, 1.4 * inch]))

    doc.build(story)


def generate_and_record_report(
    db: Session,
    dataset_id: uuid.UUID,
    user_id: uuid.UUID,
    report_type: str,
    file_format: str,
    start_date: date | None = None,
    end_date: date | None = None,
    region: str | None = None,
) -> ReportExport:
    get_dataset_or_404(db, dataset_id)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    report_id = uuid.uuid4()
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"tadbeeriq_{report_type}_{timestamp}_{str(report_id)[:8]}.{file_format}"
    out_path = REPORTS_DIR / filename

    if file_format == "pdf":
        _write_pdf_executive_report(db, dataset_id, start_date, end_date, region, out_path)
    else:
        sheets = _collect_tabular_data(db, dataset_id, report_type, start_date, end_date, region)
        if file_format == "xlsx":
            _write_excel(sheets, out_path)
        else:
            first_df = next(iter(sheets.values()))
            first_df.to_csv(out_path, index=False, encoding="utf-8")

    record = ReportExport(
        id=report_id,
        dataset_id=dataset_id,
        report_type=report_type,
        file_format=file_format,
        filters_json={
            "start_date": str(start_date) if start_date else None,
            "end_date": str(end_date) if end_date else None,
            "region": region,
            "filename": filename,
        },
        file_path=str(out_path),
        generated_by=user_id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
