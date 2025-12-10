"""Unit tests for AI Analyzer."""

import pytest
from unittest.mock import MagicMock, patch

from app.core.ai.analyzer import AIAnalyzer
from app.models.schemas import AlertSchema
from app.models.enums import AlertSeverity


class TestAIAnalyzer:
    """Test AIAnalyzer class."""
    
    @pytest.fixture
    def analyzer(self, mock_anthropic_client):
        """Create analyzer with mocked client."""
        with patch('app.core.ai.analyzer.get_anthropic_client') as mock:
            mock.return_value = mock_anthropic_client
            yield AIAnalyzer()
    
    def test_analyze_contractor_risk_found(self, analyzer, mock_anthropic_client):
        """Test contractor risk analysis when company found."""
        contractor_data = {
            "found": True,
            "inn": "12345678",
            "name": "Test Company",
            "risk_score": 45
        }
        
        mock_anthropic_client.messages.create.return_value = MagicMock(
            content=[MagicMock(
                type="text",
                text='{"risk_level": "low", "risk_score": 45, "risk_factors": ["Good history"], "recommendation": "Approve", "can_proceed": true}'
            )]
        )
        
        result = analyzer.analyze_contractor_risk(contractor_data)
        
        assert result["risk_level"] == "low"
        assert result["can_proceed"] is True
    
    def test_analyze_contractor_risk_not_found(self, analyzer):
        """Test contractor risk analysis when company not found."""
        contractor_data = {
            "found": False,
            "message": "Company not found"
        }
        
        result = analyzer.analyze_contractor_risk(contractor_data)
        
        assert result["risk_level"] == "unknown"
        assert result["can_proceed"] is False
    
    def test_explain_alerts_with_fallback(self, analyzer):
        """Test alert explanation with fallback."""
        alerts = [
            AlertSchema(
                field="contractor_name",
                severity=AlertSeverity.WARNING,
                message="Field needs verification"
            )
        ]
        
        context = {"trip_data": {}}
        
        # Test fallback when AI fails
        with patch.object(analyzer, '_parse_json_response', side_effect=Exception):
            result = analyzer.explain_alerts(alerts, context)
            
            assert len(result) > 0
            assert "field" in result[0]
            assert "explanation" in result[0]