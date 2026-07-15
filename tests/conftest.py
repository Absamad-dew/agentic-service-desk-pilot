from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from service_desk.api import PROJECT_ROOT, create_app


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = create_app(
        db_path=tmp_path / "test.sqlite3",
        knowledge_path=PROJECT_ROOT / "data" / "knowledge-base.md",
    )
    with TestClient(app) as test_client:
        yield test_client

