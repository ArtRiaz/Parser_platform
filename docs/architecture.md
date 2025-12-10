# Architecture

## Overview

The application follows a clean architecture pattern with separation of concerns:

- **API Layer**: FastAPI endpoints and middleware
- **Service Layer**: Business logic
- **Repository Layer**: Data access
- **Core Layer**: Parsers, validators, AI integration

## Components

### Parsers
- Excel file parsing
- Field detection
- Structure analysis

### Validators
- Field validation
- Business rules
- Data normalization

### AI Integration
- Field recognition
- Structure analysis
- Data quality assessment

### Services
- Proforma processing
- Trip management
- External API integration
- Notifications

## Database

PostgreSQL with SQLAlchemy ORM and Alembic migrations.

## Task Queue

Celery with Redis broker for async processing.




