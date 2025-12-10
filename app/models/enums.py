"""Application enums - shared between Pydantic and SQLAlchemy models"""

from __future__ import annotations

from enum import Enum
from typing import Tuple, List

# ==================== Alert Enums ====================

class AlertSeverity(str, Enum):
    """
    Alert severity levels
    
    - INFO: Informational message, doesn't require action
    - WARNING: Issue that should be reviewed
    - ERROR: Critical issue that must be fixed
    """
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    
    def __str__(self) -> str:
        return self.value
    
    @property
    def emoji(self) -> str:
        """Get emoji representation"""
        return {
            "info": "🔵",
            "warning": "🟡",
            "error": "🔴"
        }.get(self.value, "⚪")
    
    @property
    def is_critical(self) -> bool:
        """Check if severity is critical"""
        return self == AlertSeverity.ERROR

# ==================== Trip Enums ====================

class TripStatus(str, Enum):
    """
    Trip lifecycle status
    
    - DRAFT: Trip created but not validated
    - VALIDATED: Trip data validated, ready for creation
    - CREATED: Trip created in Teus Space
    - SUBMITTED: Trip submitted for processing
    - FAILED: Trip creation/submission failed
    """
    DRAFT = "draft"
    VALIDATED = "validated"
    CREATED = "created"
    SUBMITTED = "submitted"
    FAILED = "failed"
    
    def __str__(self) -> str:
        return self.value
    
    @property
    def is_final(self) -> bool:
        """Check if status is final"""
        return self in [TripStatus.SUBMITTED, TripStatus.FAILED]
    
    @property
    def emoji(self) -> str:
        """Get emoji representation"""
        return {
            "draft": "📝",
            "validated": "✅",
            "created": "🚚",
            "submitted": "📤",
            "failed": "❌"
        }.get(self.value, "❓")

# ==================== Proforma Enums ====================

class ProformaStatus(str, Enum):
    """
    Proforma processing status
    
    - PENDING: File uploaded, waiting to be processed
    - QUEUED: Added to processing queue
    - PROCESSING: Currently being processed
    - COMPLETED: Processing completed successfully
    - FAILED: Processing failed
    - ARCHIVED: Old record, archived for storage
    """
    PENDING = "pending"
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    ARCHIVED = "archived"
    
    def __str__(self) -> str:
        return self.value
    
    @property
    def is_final(self) -> bool:
        """Check if status is final"""
        return self in [ProformaStatus.COMPLETED, ProformaStatus.FAILED, ProformaStatus.ARCHIVED]
    
    @property
    def progress_percentage(self) -> int:
        """Get approximate progress percentage"""
        return {
            "pending": 0,
            "queued": 10,
            "processing": 50,
            "completed": 100,
            "failed": 100,
            "archived": 100
        }.get(self.value, 0)
    
    @property
    def emoji(self) -> str:
        """Get emoji representation"""
        return {
            "pending": "⏳",
            "queued": "📋",
            "processing": "⚙️",
            "completed": "✅",
            "failed": "❌",
            "archived": "📦"
        }.get(self.value, "❓")

# ==================== Risk Level Enum ====================

class RiskLevel(str, Enum):
    """
    Risk assessment levels
    
    - UNKNOWN: Risk cannot be assessed
    - LOW: Low risk, can proceed
    - MEDIUM: Medium risk, requires attention
    - HIGH: High risk, additional checks needed
    - CRITICAL: Critical risk, should not proceed
    """
    UNKNOWN = "unknown"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    
    def __str__(self) -> str:
        return self.value
    
    @property
    def emoji(self) -> str:
        """Get emoji representation"""
        return {
            "unknown": "❓",
            "low": "🟢",
            "medium": "🟡",
            "high": "🟠",
            "critical": "🔴"
        }.get(self.value, "⚪")
    
    @property
    def can_proceed(self) -> bool:
        """Check if can proceed with this risk level"""
        return self in [RiskLevel.LOW, RiskLevel.MEDIUM]
    
    @property
    def score_range(self) -> Tuple[int, int]:
        """Get score range for this level (0-100)"""
        return {
            "unknown": (0, 0),
            "low": (0, 30),
            "medium": (31, 60),
            "high": (61, 85),
            "critical": (86, 100)
        }.get(self.value, (0, 0))

# ==================== Currency Enum ====================

class Currency(str, Enum):
    """Supported currencies"""
    UAH = "UAH"  # Ukrainian Hryvnia
    USD = "USD"  # US Dollar
    EUR = "EUR"  # Euro
    PLN = "PLN"  # Polish Zloty
    
    def __str__(self) -> str:
        return self.value
    
    @property
    def symbol(self) -> str:
        """Get currency symbol"""
        return {
            "UAH": "₴",
            "USD": "$",
            "EUR": "€",
            "PLN": "zł"
        }.get(self.value, self.value)

# ==================== Notification Type Enum ====================

class NotificationType(str, Enum):
    """Notification types"""
    EMAIL = "email"
    SLACK = "slack"
    WEBHOOK = "webhook"
    SMS = "sms"
    
    def __str__(self) -> str:
        return self.value

# ==================== Event Type Enum ====================

class EventType(str, Enum):
    """Webhook event types"""
    PROFORMA_UPLOADED = "proforma.uploaded"
    PROFORMA_PROCESSING = "proforma.processing"
    PROFORMA_COMPLETED = "proforma.completed"
    PROFORMA_FAILED = "proforma.failed"
    TRIP_CREATED = "trip.created"
    TRIP_SUBMITTED = "trip.submitted"
    TRIP_FAILED = "trip.failed"
    ALERT_CREATED = "alert.created"
    ALERT_RESOLVED = "alert.resolved"
    
    def __str__(self) -> str:
        return self.value

# ==================== User Role Enum (для будущего) ====================

class UserRole(str, Enum):
    """User roles for RBAC"""
    ADMIN = "admin"
    MANAGER = "manager"
    OPERATOR = "operator"
    VIEWER = "viewer"
    
    def __str__(self) -> str:
        return self.value
    
    @property
    def permissions(self) -> List[str]:
        """Get permissions for this role"""
        return {
            "admin": ["*"],  # All permissions
            "manager": ["read", "write", "create_trip", "manage_mappings"],
            "operator": ["read", "write", "create_trip"],
            "viewer": ["read"]
        }.get(self.value, [])

# ==================== Helper Functions ====================

def get_risk_level_from_score(score: int) -> RiskLevel:
    """
    Convert risk score (0-100) to risk level
    
    Args:
        score: Risk score from 0 to 100
        
    Returns:
        Corresponding RiskLevel
    """
    if score < 0 or score > 100:
        return RiskLevel.UNKNOWN
    
    if score <= 30:
        return RiskLevel.LOW
    elif score <= 60:
        return RiskLevel.MEDIUM
    elif score <= 85:
        return RiskLevel.HIGH
    else:
        return RiskLevel.CRITICAL

def get_status_color(status: ProformaStatus | TripStatus) -> str:
    """
    Get color for status (for UI)
    
    Returns:
        Color name or hex code
    """
    if isinstance(status, ProformaStatus):
        return {
            ProformaStatus.PENDING: "#FFA500",      # Orange
            ProformaStatus.QUEUED: "#4169E1",       # Royal Blue
            ProformaStatus.PROCESSING: "#00BFFF",   # Deep Sky Blue
            ProformaStatus.COMPLETED: "#32CD32",    # Lime Green
            ProformaStatus.FAILED: "#DC143C",       # Crimson
            ProformaStatus.ARCHIVED: "#808080"      # Gray
        }.get(status, "#000000")
    
    if isinstance(status, TripStatus):
        return {
            TripStatus.DRAFT: "#FFA500",
            TripStatus.VALIDATED: "#4169E1",
            TripStatus.CREATED: "#32CD32",
            TripStatus.SUBMITTED: "#00FA9A",
            TripStatus.FAILED: "#DC143C"
        }.get(status, "#000000")
    
    return "#000000"

# ==================== Export all ====================

__all__ = [
    # Enums
    "AlertSeverity",
    "TripStatus",
    "ProformaStatus",
    "RiskLevel",
    "Currency",
    "NotificationType",
    "EventType",
    "UserRole",
    
    # Helper functions
    "get_risk_level_from_score",
    "get_status_color",
]




