import enum


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    ANALYST = "analyst"
    VIEWER = "viewer"


class DatasetSourceType(str, enum.Enum):
    SYNTHETIC_DEMO = "synthetic_demo"
    GENERIC_RETAIL = "generic_retail"
    OLIST = "olist"
    ROSSMANN = "rossmann"


class ETLStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    COMPLETED_WITH_WARNINGS = "completed_with_warnings"
    FAILED = "failed"


class QualitySeverity(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class OrderStatus(str, enum.Enum):
    DELIVERED = "delivered"
    SHIPPED = "shipped"
    PROCESSING = "processing"
    CANCELLED = "cancelled"
    RETURNED = "returned"
