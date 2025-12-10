"""Unit tests for enums."""

import pytest

from app.models.enums import AlertSeverity, TripStatus, ProformaStatus


class TestAlertSeverity:
    """Test AlertSeverity enum."""
    
    def test_values(self):
        """Test enum values."""
        assert AlertSeverity.INFO.value == "info"
        assert AlertSeverity.WARNING.value == "warning"
        assert AlertSeverity.ERROR.value == "error"
    
    def test_emoji_property(self):
        """Test emoji property."""
        assert AlertSeverity.INFO.emoji == "ℹ️"
        assert AlertSeverity.WARNING.emoji == "⚠️"
        assert AlertSeverity.ERROR.emoji == "❌"
    
    def test_is_critical_method(self):
        """Test is_critical method."""
        assert not AlertSeverity.INFO.is_critical()
        assert not AlertSeverity.WARNING.is_critical()
        assert AlertSeverity.ERROR.is_critical()


class TestTripStatus:
    """Test TripStatus enum."""
    
    def test_values(self):
        """Test enum values."""
        assert TripStatus.CREATED.value == "created"
        assert TripStatus.VALIDATED.value == "validated"
        assert TripStatus.IN_PROGRESS.value == "in_progress"
    
    def test_emoji_property(self):
        """Test emoji property."""
        assert TripStatus.CREATED.emoji == "🆕"
        assert TripStatus.COMPLETED.emoji == "✅"


class TestProformaStatus:
    """Test ProformaStatus enum."""
    
    def test_values(self):
        """Test enum values."""
        assert ProformaStatus.PENDING.value == "pending"
        assert ProformaStatus.COMPLETED.value == "completed"
        assert ProformaStatus.FAILED.value == "failed"
    
    def test_can_proceed_method(self):
        """Test can_proceed method."""
        assert ProformaStatus.PENDING.can_proceed()
        assert ProformaStatus.QUEUED.can_proceed()
        assert not ProformaStatus.FAILED.can_proceed()