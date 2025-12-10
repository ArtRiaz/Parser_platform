"""Pydantic schemas for request/response validation"""

from pydantic import BaseModel, Field, field_validator, ConfigDict
from datetime import datetime
from typing import Optional, List, Dict, Any

# ✅ Импортировать все енумы из enums.py
from app.models.enums import (
    AlertSeverity,
    TripStatus,
    ProformaStatus,
    RiskLevel,
    Currency,
)

# ==================== Alert Schemas ====================

class AlertSchema(BaseModel):
    """Alert schema"""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "field": "contractor_inn",
                "severity": "warning",
                "message": "ІПН має бути 10 цифр",
                "suggestion": "Перевірте формат ІПН",
                "details": {"found_length": 8}
            }
        }
    )

    field: str = Field(..., description="Field name where alert occurred")
    severity: AlertSeverity = Field(..., description="Alert severity level")
    message: str = Field(..., description="Alert message")
    suggestion: Optional[str] = Field(None, description="Suggested fix or action")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional details")


class AlertExplanationSchema(BaseModel):
    """Explained alert with AI-generated explanation"""
    model_config = ConfigDict(from_attributes=True)

    field: str
    original_message: str
    explanation: str = Field(..., description="Human-friendly explanation")
    importance: str = Field(..., description="critical|high|medium|low")
    recommended_action: str = Field(..., description="What to do")
    can_ignore: bool = Field(False, description="Can this alert be safely ignored")


# ==================== Trip Schemas ====================

class TripDataSchema(BaseModel):
    """Trip data structure after parsing"""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "contractor_name": "ТОВ Транспорт Плюс",
                "contractor_inn": "1234567890",
                "route": "Київ - Львів",
                "departure_point": "Київ, вул. Хрещатик 1",
                "arrival_point": "Львів, пр. Свободи 10",
                "departure_date": "2025-01-15T09:00:00",
                "cargo_description": "Будівельні матеріали",
                "cargo_weight": 15.5,
                "cost": 25000,
                "currency": "UAH"
            }
        }
    )

    # Contractor
    contractor_code: Optional[str] = Field(None, description="Contractor code")
    contractor_name: str = Field(..., description="Contractor name")
    contractor_inn: Optional[str] = Field(None, description="ІПН (Individual Tax Number)")
    contractor_edrpou: Optional[str] = Field(None, description="ЄДРПОУ code")

    # Route
    route: str = Field(..., description="Route description")
    departure_point: str = Field(..., description="Departure point")
    departure_point_code: Optional[str] = Field(None, description="Departure point code")
    arrival_point: str = Field(..., description="Arrival point")
    arrival_point_code: Optional[str] = Field(None, description="Arrival point code")

    # Dates
    departure_date: datetime = Field(..., description="Departure date and time")
    arrival_date: Optional[datetime] = Field(None, description="Arrival date and time")

    # Cargo
    cargo_description: str = Field(..., description="Cargo description")
    cargo_weight: float = Field(..., gt=0, description="Cargo weight in tons")
    cargo_volume: Optional[float] = Field(None, ge=0, description="Cargo volume in cubic meters")

    # Financial
    cost: float = Field(..., ge=0, description="Trip cost")
    currency: str = Field(default="UAH", description="Currency code")

    # Vehicle
    vehicle_type: Optional[str] = Field(None, description="Vehicle type")
    vehicle_number: Optional[str] = Field(None, description="Vehicle registration number")

    # Driver
    driver_name: Optional[str] = Field(None, description="Driver name")
    driver_phone: Optional[str] = Field(None, description="Driver phone number")

    # Additional
    notes: Optional[str] = Field(None, description="Additional notes")
    documents: Optional[List[str]] = Field(default_factory=list, description="Related document IDs")

    # Metadata
    status: TripStatus = Field(default=TripStatus.DRAFT, description="Trip status")
    raw_data: Optional[Dict[str, Any]] = Field(None, description="Raw parsed data")

    @field_validator('departure_date', 'arrival_date', mode='before')
    @classmethod
    def parse_dates(cls, v):
        """Parse dates from various formats"""
        if isinstance(v, str):
            from dateutil import parser
            return parser.parse(v)
        return v

    @field_validator('currency')
    @classmethod
    def validate_currency(cls, v):
        """Validate currency code"""
        allowed = ['UAH', 'USD', 'EUR', 'PLN']
        if v.upper() not in allowed:
            raise ValueError(f"Currency must be one of: {', '.join(allowed)}")
        return v.upper()

    @field_validator('contractor_inn', 'contractor_edrpou')
    @classmethod
    def validate_tax_number(cls, v):
        """Validate Ukrainian tax numbers"""
        if v and not v.isdigit():
            raise ValueError("Tax number must contain only digits")
        return v


class TripCreateRequest(BaseModel):
    """Request to create trip manually"""
    trip_data: TripDataSchema


class TripUpdateRequest(BaseModel):
    """Request to update trip"""
    trip_data: TripDataSchema


class TripResponse(BaseModel):
    """Trip response"""
    model_config = ConfigDict(from_attributes=True)

    id: str
    teus_trip_id: Optional[str]
    trip_data: TripDataSchema
    status: TripStatus
    created_at: datetime
    updated_at: Optional[datetime]


# ==================== Proforma Schemas ====================

class ParsedProformaSchema(BaseModel):
    """Result of proforma parsing"""
    model_config = ConfigDict(from_attributes=True)

    file_name: str = Field(..., description="Original filename")
    parsed_at: datetime = Field(default_factory=datetime.utcnow)
    trip_data: TripDataSchema
    alerts: List[AlertSchema] = Field(default_factory=list, description="Parsing alerts")
    confidence_score: float = Field(..., ge=0, le=100, description="AI confidence score")
    field_mapping: Dict[str, str] = Field(..., description="Field mapping used")


class RiskAssessmentSchema(BaseModel):
    """Risk assessment result"""
    model_config = ConfigDict(from_attributes=True)

    overall_risk: str = Field(..., description="low|medium|high")
    risk_score: Optional[int] = Field(
        None,
        ge=0,
        le=100,
        description="Risk score 0-100 (optional, may be omitted by AI)"
    )
    risk_factors: List[str] = Field(default_factory=list, description="List of risk factors")
    confidence: float = Field(..., ge=0, le=1, description="Confidence in assessment")
    can_proceed: bool = Field(..., description="Can proceed with this trip")
    special_notes: Optional[str] = Field(None, description="Additional notes")


class ContractorRiskSchema(BaseModel):
    """Contractor risk assessment"""
    model_config = ConfigDict(from_attributes=True)

    risk_level: str = Field(..., description="low|medium|high|unknown")
    risk_score: Optional[int] = Field(None, ge=0, le=100)
    risk_factors: List[str] = Field(default_factory=list)
    legal_status: Optional[str] = None
    recommendation: str
    can_proceed: bool


class ProcessingResultSchema(BaseModel):
    """Final result of proforma processing"""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "proforma_id": "550e8400-e29b-41d4-a716-446655440000",
                "status": "success",
                "trip_id": "TRIP-12345",
                "ai_summary": "Рейс Київ-Львів на 15 тонн будматеріалів. Контрагент надійний.",
                "ai_recommendations": "✅ Рейс можна підтверджувати. Контрагент має низький ризик.",
                "processing_time": 3.45
            }
        }
    )

    proforma_id: str = Field(..., description="Proforma ID")
    status: str = Field(..., description="Processing status: success|partial|failed")
    trip_id: Optional[str] = Field(None, description="Created trip ID (if auto-created)")
    trip_data: TripDataSchema
    alerts: List[AlertSchema] = Field(default_factory=list)

    # AI Analysis Results
    ai_summary: Optional[str] = Field(None, description="AI-generated summary")
    ai_recommendations: Optional[str] = Field(None, description="AI recommendations for manager")
    ai_risk_assessment: Optional[RiskAssessmentSchema] = Field(None, description="AI risk assessment")
    ai_alert_explanations: Optional[List[AlertExplanationSchema]] = Field(None, description="Explained alerts")

    # Contractor Analysis
    contractor_risk_assessment: Optional[ContractorRiskSchema] = Field(None, description="Contractor risk")
    youscore_data: Optional[Dict[str, Any]] = Field(None, description="YouControl data")

    # Metadata
    processing_time: float = Field(..., description="Processing time in seconds")
    confidence_score: Optional[float] = Field(None, ge=0, le=100, description="Overall confidence")


class ProformaStatusResponse(BaseModel):
    """Proforma processing status"""
    model_config = ConfigDict(from_attributes=True)

    proforma_id: str
    status: ProformaStatus
    progress: int = Field(..., ge=0, le=100, description="Progress percentage")
    created_at: datetime
    processed_at: Optional[datetime]
    error_message: Optional[str] = None


class ProformaListItem(BaseModel):
    """Proforma list item"""
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    status: ProformaStatus
    confidence_score: Optional[float]
    uploaded_by: str
    created_at: datetime
    processed_at: Optional[datetime]


class ProformaListResponse(BaseModel):
    """Proforma list response"""
    total: int
    skip: int = 0
    limit: int = 50
    items: List[ProformaListItem]


# ==================== Mapping Schemas ====================

class FieldMappingConfigSchema(BaseModel):
    """Field mapping configuration for admin panel"""
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "template_name": "Ukrainian Standard",
                "description": "Standard Ukrainian proforma format",
                "field_mappings": {
                    "contractor_name": "Перевізник",
                    "route": "Маршрут",
                    "cargo_description": "Опис вантажу"
                },
                "synonyms": {
                    "contractor_name": ["Контрагент", "Компанія", "Перевозчик"]
                },
                "required_fields": ["contractor_name", "route", "cargo_description"],
                "created_by": "admin"
            }
        }
    )

    template_name: str = Field(..., description="Template name")
    description: Optional[str] = Field(None, description="Template description")
    field_mappings: Dict[str, str] = Field(..., description="Field mappings: {target_field: source_pattern}")
    synonyms: Dict[str, List[str]] = Field(default_factory=dict, description="Synonyms: {field: [variations]}")
    required_fields: List[str] = Field(default_factory=list, description="Required fields")
    is_active: bool = Field(default=True, description="Is template active")
    created_by: str = Field(..., description="Creator user ID")

    @field_validator('field_mappings')
    @classmethod
    def validate_field_mappings(cls, v):
        """Validate field mappings"""
        if not v:
            raise ValueError("field_mappings cannot be empty")
        return v


class FieldMappingResponse(BaseModel):
    """Field mapping response"""
    model_config = ConfigDict(from_attributes=True)

    id: str
    template_name: str
    description: Optional[str]
    is_active: bool
    usage_count: int = 0
    success_rate: Optional[float]
    created_at: datetime


class MappingTestRequest(BaseModel):
    """Request to test mapping on sample data"""
    sample_data: Dict[str, Any] = Field(..., description="Sample Excel data")


class MappingTestResponse(BaseModel):
    """Mapping test result"""
    success: bool
    trip_data: Optional[TripDataSchema]
    alerts: Optional[List[AlertSchema]]
    confidence: Optional[float]
    error: Optional[str]


# ==================== Upload Schemas ====================

class UploadResponse(BaseModel):
    """Upload response"""
    proforma_id: str
    status: str = Field(..., description="queued|processing|completed")
    task_id: Optional[str] = Field(None, description="Celery task ID")
    message: str


# ==================== Alert Management Schemas ====================

class AlertListResponse(BaseModel):
    """Alert list response"""
    total: int
    items: List[AlertSchema]


class AlertSummaryResponse(BaseModel):
    """Alert summary statistics"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "total": 42,
                "by_severity": {
                    "error": 5,
                    "warning": 20,
                    "info": 17
                }
            }
        }
    )

    total: int
    by_severity: Dict[str, int] = Field(..., description="Count by severity")


class AlertResolveRequest(BaseModel):
    """Request to resolve alert"""
    resolution_note: Optional[str] = Field(None, description="Resolution note")


# ==================== Statistics Schemas ====================

class DailyStatsResponse(BaseModel):
    """Daily statistics"""
    date: str
    total: int
    success: int
    failed: int
    with_alerts: int
    average_processing_time: Optional[float]


class TripStatisticsResponse(BaseModel):
    """Trip statistics"""
    total: int
    by_status: Dict[str, int]
    total_cost: float
    average_cost: float
    top_contractors: List[Dict[str, Any]]


# ==================== Health Check Schemas ====================

class HealthCheckResponse(BaseModel):
    """Health check response"""
    status: str = Field(..., description="healthy|degraded|unhealthy")
    version: str
    environment: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class DetailedHealthCheckResponse(BaseModel):
    """Detailed health check response"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "healthy",
                "checks": {
                    "database": "healthy",
                    "redis": "healthy",
                    "anthropic_api": "healthy",
                    "teus_api": "healthy"
                },
                "timestamp": "2025-01-15T10:30:00Z"
            }
        }
    )

    status: str
    checks: Dict[str, str] = Field(..., description="Service health checks")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ==================== Error Response Schemas ====================

class ErrorResponse(BaseModel):
    """Error response"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Invalid file format",
                    "details": {
                        "field": "file",
                        "reason": "Only .xlsx and .xls files are allowed"
                    }
                }
            }
        }
    )

    error: Dict[str, Any] = Field(..., description="Error details")


# ==================== Webhook Schemas ====================

class WebhookEventSchema(BaseModel):
    """Webhook event payload"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "event": "proforma.processed",
                "data": {
                    "proforma_id": "550e8400-e29b-41d4-a716-446655440000",
                    "status": "completed",
                    "trip_id": "TRIP-12345"
                },
                "timestamp": "2025-01-15T10:30:00Z"
            }
        }
    )

    event: str = Field(..., description="Event type")
    data: Dict[str, Any] = Field(..., description="Event data")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ==================== User Schemas (для будущей аутентификации) ====================

class UserBase(BaseModel):
    """Base user schema"""
    email: str = Field(..., description="User email")
    full_name: Optional[str] = Field(None, description="Full name")


class UserCreate(UserBase):
    """User creation schema"""
    password: str = Field(..., min_length=8, description="Password")


class UserResponse(UserBase):
    """User response schema"""
    model_config = ConfigDict(from_attributes=True)

    id: str
    is_active: bool = True
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT token response"""
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 3600


# ==================== Export all schemas ====================

__all__ = [
    # Enums (re-exported from enums.py for convenience)
    "AlertSeverity",
    "TripStatus",
    "ProformaStatus",

    # Alerts
    "AlertSchema",
    "AlertExplanationSchema",
    "AlertListResponse",
    "AlertSummaryResponse",
    "AlertResolveRequest",

    # Trips
    "TripDataSchema",
    "TripCreateRequest",
    "TripUpdateRequest",
    "TripResponse",
    "TripStatisticsResponse",

    # Proforma
    "ParsedProformaSchema",
    "ProcessingResultSchema",
    "ProformaStatusResponse",
    "ProformaListItem",
    "ProformaListResponse",

    # Risk Assessment
    "RiskAssessmentSchema",
    "ContractorRiskSchema",

    # Mapping
    "FieldMappingConfigSchema",
    "FieldMappingResponse",
    "MappingTestRequest",
    "MappingTestResponse",

    # Upload
    "UploadResponse",

    # Health
    "HealthCheckResponse",
    "DetailedHealthCheckResponse",

    # Statistics
    "DailyStatsResponse",

    # Webhook
    "WebhookEventSchema",

    # Error
    "ErrorResponse",

    # User (future)
    "UserBase",
    "UserCreate",
    "UserResponse",
    "TokenResponse",
]
