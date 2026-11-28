"""의존성 조립 컨테이너 (Composition Root)."""
from __future__ import annotations

from mcp_server.adapters.casbin_enforcer import CasbinReBACEnforcer
from mcp_server.adapters.confluence_http_client import HttpConfluenceClient
from mcp_server.adapters.iam_http_client import HttpIAMClient
from mcp_server.adapters.jwt_provider import JwtSSOProvider
from mcp_server.adapters.settings import settings
from mcp_server.mcp.server import createMcpServer
from mcp_server.service.confluence_service import AuthorizedConfluenceService

if settings.iamMode.lower() == "http":
    iamClient = HttpIAMClient()
else:
    from test_infra.mocks.iam_mock_client import MockIAMClient

    iamClient = MockIAMClient()

ssoProvider = JwtSSOProvider(iamClient=iamClient)
casbinEnforcer = CasbinReBACEnforcer(iamClient=iamClient)

if settings.confluenceMode.lower() == "real":
    confluenceClient = HttpConfluenceClient()
else:
    from test_infra.mocks.confluence_mock_client import MockConfluenceClient

    confluenceClient = MockConfluenceClient()

authorizedService = AuthorizedConfluenceService(
    iamClient=iamClient,
    enforcer=casbinEnforcer,
    confluenceClient=confluenceClient,
)
mcpServer = createMcpServer(authorizedService)
mcpHttpApp = mcpServer.streamable_http_app(streamable_http_path="/")
