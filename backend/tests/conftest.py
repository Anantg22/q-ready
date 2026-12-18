from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, get_db
from app.main import app


@pytest.fixture
def client(tmp_path) -> Generator[TestClient, None, None]:
    test_database_url = f"sqlite:///{tmp_path / 'q_ready_test.db'}"
    test_engine = create_engine(test_database_url, connect_args={"check_same_thread": False})
    testing_session_local = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def organization_payload() -> dict[str, str]:
    return {
        "name": "Acme Fintech",
        "organization_type": "Fintech",
        "industry": "Digital Lending",
    }


@pytest.fixture
def asset_payload() -> dict[str, str]:
    return {
        "hostname": "api.acmefin.example",
        "url": "https://api.acmefin.example/v1",
        "asset_name": "Public Lending API",
        "asset_type": "API",
        "data_sensitivity": "Highly Confidential",
        "confidentiality_horizon": "5+ years",
        "business_criticality": "Critical",
        "internet_exposure": "Public",
        "crypto_agility_readiness": "Unknown",
        "status": "Active",
    }


@pytest.fixture
def legacy_asset_payload(asset_payload: dict[str, str]) -> dict[str, str]:
    payload = asset_payload.copy()
    payload["hostname"] = "legacy-demo.example"
    payload["url"] = "https://legacy-demo.example"
    payload["asset_name"] = "Legacy Customer Portal"
    payload["asset_type"] = "Customer Portal"
    return payload


@pytest.fixture
def created_organization(client: TestClient, organization_payload: dict[str, str]) -> dict:
    response = client.post("/api/organizations", json=organization_payload)
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def created_asset(client: TestClient, created_organization: dict, asset_payload: dict[str, str]) -> dict:
    response = client.post(f"/api/organizations/{created_organization['id']}/assets", json=asset_payload)
    assert response.status_code == 201
    return response.json()