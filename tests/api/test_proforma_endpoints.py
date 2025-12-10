"""API tests for proforma endpoints."""

import pytest
from io import BytesIO


class TestProformaEndpoints:
    """Test proforma API endpoints."""
    
    @pytest.mark.skip("Requires authentication setup")
    def test_upload_proforma(self, client, sample_excel_file):
        """Test proforma upload."""
        with open(sample_excel_file, "rb") as f:
            response = client.post(
                "/api/v1/proforma/upload",
                files={"file": ("test.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                data={"async_processing": "true"}
            )
        
        assert response.status_code in [200, 201, 202]
    
    @pytest.mark.skip("Requires authentication setup")
    def test_get_proforma_status(self, client):
        """Test getting proforma status."""
        response = client.get("/api/v1/proforma/test-id-123/status")
        
        # Expect 404 for non-existent proforma or 401 without auth
        assert response.status_code in [401, 404]