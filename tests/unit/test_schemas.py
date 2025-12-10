"""Unit tests for Pydantic schemas."""

import pytest
from pydantic import ValidationError

from app.models.schemas import (
    TripDataSchema,
    AlertSchema,
    ProcessingResultSchema,
)
from app.models.enums import AlertSeverity


class TestTripDataSchema:
    """Test TripDataSchema."""
    
    def test_valid_trip_data(self, sample_trip_data):
        """Test valid trip data."""
        trip = TripDataSchema(**sample_trip_data)
        
        assert trip.contractor_name == "Test Contractor LLC"
        assert trip.contractor_inn == "12345678"
        assert trip.route == "Kyiv - Lviv"
    
    def test_missing_required_fields(self):
        """Test validation with missing fields."""
        with pytest.raises(ValidationError) as exc_info:
            TripDataSchema(contractor_name="Test")
        
        errors = exc_info.value.errors()
        assert len(errors) > 0
    
    def test_date_parsing(self):
        """Test date field parsing."""
        trip = TripDataSchema(
            contractor_name="Test",
            departure_date="2025-01-15"
        )
        
        assert trip.departure_date is not None


class TestAlertSchema:
    """Test AlertSchema."""
    
    def test_create_alert(self):
        """Test creating alert."""
        alert = AlertSchema(
            field="contractor_name",
            severity=AlertSeverity.WARNING,
            message="Field may need verification"
        )
        
        assert alert.field == "contractor_name"
        assert alert.severity == AlertSeverity.WARNING
        assert alert.message == "Field may need verification"
    
    def test_alert_with_details(self):
        """Test alert with details."""
        alert = AlertSchema(
            field="cost",
            severity=AlertSeverity.ERROR,
            message="Invalid cost",
            details={"expected": "> 0", "actual": -100}
        )
        
        assert alert.details["expected"] == "> 0"
        assert alert.details["actual"] == -100


class TestProcessingResultSchema:
    """Test ProcessingResultSchema."""
    
    def test_create_result(self, sample_trip_data):
        """Test creating processing result."""
        trip = TripDataSchema(**sample_trip_data)
        
        result = ProcessingResultSchema(
            proforma_id="test-123",
            status="success",
            trip_data=trip,
            alerts=[],
            processing_time=1.5,
            confidence_score=85.0
        )
        
        assert result.proforma_id == "test-123"
        assert result.status == "success"
        assert result.processing_time == 1.5
        assert result.confidence_score == 85.0