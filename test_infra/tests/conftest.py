"""공통 Pytest 픽스처."""
import pytest
from fastapi.testclient import TestClient

from mcp_server.adapters.casbin_enforcer import CasbinReBACEnforcer
from mcp_server.http.app import app
from mcp_server.service.confluence_service import AuthorizedConfluenceService
from test_infra.mocks.confluence_mock_client import MockConfluenceClient
from test_infra.mocks.iam_mock_client import MockIAMClient


@pytest.fixture()
def freshService():
    iam = MockIAMClient()
    enforcer = CasbinReBACEnforcer(iamClient=iam)
    confluence = MockConfluenceClient()
    return (
        iam,
        enforcer,
        confluence,
        AuthorizedConfluenceService(iam, enforcer, confluence),
    )


@pytest.fixture(scope="module")
def apiClient():
    with TestClient(app) as client:
        yield client
