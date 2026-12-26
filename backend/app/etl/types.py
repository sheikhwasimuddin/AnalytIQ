from dataclasses import dataclass, field
from datetime import date
from typing import Any

import pandas as pd

from app.models.enums import DatasetSourceType, QualitySeverity


@dataclass
class QualityIssue:
    severity: QualitySeverity
    rule_name: str
    message: str
    column_name: str | None = None
    affected_rows: int = 0
    sample_values: list[Any] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity.value,
            "rule_name": self.rule_name,
            "column_name": self.column_name,
            "affected_rows": self.affected_rows,
            "message": self.message,
            "sample_values": self.sample_values[:5],
        }


@dataclass
class QualityReport:
    source_type: DatasetSourceType
    rows_extracted: int = 0
    rows_valid: int = 0
    rows_dropped: int = 0
    duplicates_removed: int = 0
    missing_imputed: int = 0
    anomalies_flagged: int = 0
    detected_columns: list[str] = field(default_factory=list)
    issues: list[QualityIssue] = field(default_factory=list)

    @property
    def has_warnings_or_errors(self) -> bool:
        return any(
            issue.severity in (QualitySeverity.WARNING, QualitySeverity.ERROR)
            for issue in self.issues
        )

    @property
    def completeness_score(self) -> float:
        if self.rows_extracted == 0:
            return 0.0
        ratio = max(0.0, min(1.0, self.rows_valid / self.rows_extracted))
        return round(ratio * 100.0, 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_type": self.source_type.value,
            "rows_extracted": self.rows_extracted,
            "rows_valid": self.rows_valid,
            "rows_dropped": self.rows_dropped,
            "duplicates_removed": self.duplicates_removed,
            "missing_imputed": self.missing_imputed,
            "anomalies_flagged": self.anomalies_flagged,
            "completeness_score": self.completeness_score,
            "detected_columns": self.detected_columns,
            "issues": [issue.to_dict() for issue in self.issues],
        }


@dataclass
class TransformedDataset:
    source_type: DatasetSourceType
    quality_report: QualityReport
    date_range_start: date | None = None
    date_range_end: date | None = None
    customers_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    products_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    orders_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    order_items_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    daily_store_metrics_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    expenses_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    inventory_snapshots_df: pd.DataFrame = field(default_factory=pd.DataFrame)
