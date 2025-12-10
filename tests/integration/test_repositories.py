"""Integration tests for repositories."""

import pytest
import uuid
from datetime import datetime

from app.db.models.proforma import Proforma
from app.models.enums import ProformaStatus
from app.db.repositories.proforma_repo import SyncProformaRepository


@pytest.mark.integration
class TestProformaRepository:
    """Test ProformaRepository."""
    
    def test_create_proforma(self, db_session):
        """Test creating proforma."""
        repo = SyncProformaRepository(db_session)
        
        proforma_data = {
            "id": uuid.uuid4(),
            "filename": "test.xlsx",
            "file_path": "/uploads/test.xlsx",
            "file_size": 1000,
            "status": ProformaStatus.PENDING,
            "uploaded_by": "test_user",
            "created_at": datetime.utcnow()
        }
        
        proforma = repo.create(proforma_data)
        
        assert proforma["filename"] == "test.xlsx"
        assert proforma["status"] == ProformaStatus.PENDING
    
    def test_get_proforma(self, db_session):
        """Test getting proforma by ID."""
        repo = SyncProformaRepository(db_session)
        
        proforma_id = uuid.uuid4()
        
        # Create
        repo.create({
            "id": proforma_id,
            "filename": "test.xlsx",
            "file_path": "/uploads/test.xlsx",
            "file_size": 1000,
            "status": ProformaStatus.PENDING,
            "uploaded_by": "test_user",
            "created_at": datetime.utcnow()
        })
        
        # Get
        proforma = repo.get(str(proforma_id))
        
        assert proforma is not None
        assert proforma["filename"] == "test.xlsx"