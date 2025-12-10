"""Pytest configuration and fixtures."""

import os
import sys
from pathlib import Path
from typing import AsyncGenerator, Generator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.main import app
from app.db.base import Base
from app.core.config import Settings, get_settings
from app.db.session import get_db


# ============================================================
#   Test Settings
# ============================================================

@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Override settings for testing."""
    return Settings(
        ENVIRONMENT="testing",
        DEBUG=True,
        DATABASE_URL="sqlite:///:memory:",
        REDIS_URL="redis://localhost:6379/15",
        ANTHROPIC_API_KEY="test-key",
        SECRET_KEY="test-secret-key-32-characters-long",
    )


# ============================================================
#   Database Fixtures
# ============================================================

@pytest.fixture(scope="function")
def db_engine():
    """Create test database engine."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(scope="function")
def db_session(db_engine) -> Generator[Session, None, None]:
    """Create test database session."""
    SessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=db_engine,
    )
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


# ============================================================
#   FastAPI Test Client
# ============================================================

@pytest.fixture(scope="function")
def client(db_session, test_settings) -> TestClient:
    """Create FastAPI test client."""
    
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    
    def override_get_settings():
        return test_settings
    
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_get_settings
    
    with TestClient(app) as test_client:
        yield test_client
    
    app.dependency_overrides.clear()


# ============================================================
#   Mock External Services
# ============================================================

@pytest.fixture
def mock_anthropic_client():
    """Mock Anthropic API client."""
    mock = MagicMock()
    mock.messages.create.return_value = MagicMock(
        content=[
            MagicMock(
                type="text",
                text='{"field1": "value1", "field2": "value2"}'
            )
        ]
    )
    return mock


@pytest.fixture
def mock_teus_client():
    """Mock Teus Space API client."""
    mock = MagicMock()
    mock.create_trip.return_value = {"trip_id": "test-trip-123"}
    mock.find_contractor.return_value = {
        "code": "TEST001",
        "name": "Test Contractor"
    }
    mock.find_point.return_value = {
        "code": "KYIV",
        "name": "Kyiv"
    }
    return mock


@pytest.fixture
def mock_youcontrol_client():
    """Mock YouControl API client."""
    mock = MagicMock()
    mock.get_company_info.return_value = {
        "found": True,
        "inn": "12345678",
        "name": "Test Company",
        "risk_score": 45,
    }
    return mock


# ============================================================
#   Sample Data
# ============================================================

@pytest.fixture
def sample_trip_data():
    """Sample trip data for testing."""
    return {
        "contractor_name": "Test Contractor LLC",
        "contractor_inn": "12345678",
        "contractor_edrpou": "12345678",
        "route": "Kyiv - Lviv",
        "departure_point": "Kyiv",
        "arrival_point": "Lviv",
        "departure_date": "2025-01-15",
        "cargo_description": "Test cargo",
        "cargo_weight": 1000.0,
        "cost": 5000.0,
        "currency": "UAH",
        "vehicle_number": "AA1234BB",
        "driver_name": "John Doe",
    }


@pytest.fixture
def sample_excel_file(tmp_path):
    """Create sample Excel file for testing."""
    from openpyxl import Workbook
    
    wb = Workbook()
    ws = wb.active
    
    # Headers
    ws['A1'] = 'Перевізник'
    ws['B1'] = 'ЄДРПОУ'
    ws['C1'] = 'Маршрут'
    ws['D1'] = 'Дата відправлення'
    ws['E1'] = 'Вантаж'
    
    # Data
    ws['A2'] = 'Test Contractor'
    ws['B2'] = '12345678'
    ws['C2'] = 'Kyiv - Lviv'
    ws['D2'] = '2025-01-15'
    ws['E2'] = 'Test cargo'
    
    file_path = tmp_path / "test_proforma.xlsx"
    wb.save(file_path)
    
    return file_path


# ============================================================
#   Async Fixtures
# ============================================================

@pytest.fixture
async def async_client(db_session, test_settings) -> AsyncGenerator:
    """Create async FastAPI test client."""
    from httpx import AsyncClient
    
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    
    def override_get_settings():
        return test_settings
    
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_get_settings
    
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client
    
    app.dependency_overrides.clear()


# ============================================================
#   Markers
# ============================================================

def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )
    config.addinivalue_line(
        "markers", "integration: marks tests as integration tests"
    )
    config.addinivalue_line(
        "markers", "unit: marks tests as unit tests"
    )
    config.addinivalue_line(
        "markers", "api: marks tests as API tests"
    )