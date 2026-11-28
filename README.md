# `mcp_atlassian_confluence_ReBAC`

사내 **SSO(OIDC/JWT)** + **IAM 기능권한(`CFR 101 / 202 / 303`)** + **Apache Casbin ReBAC**를 결합하여  
AI Agent가 Confluence MCP 서버를 호출할 때 발생할 수 있는 **대리인 혼동(Confused Deputy Problem)**을 원천 차단하는 프로젝트입니다.

---

## 1. 상위 2갈래 프로젝트 구조 (`mcp_server/` vs `test_infra/`)

```text
mcp_atlassian_confluence_ReBAC/
├── mcp_server/                  # [1] 실제 MCP 서버 핵심 코드
│   ├── domain/                  # 도메인 모델, 예외, Casbin 규칙 상수
│   ├── ports/                   # IAM / Confluence / Authz / SSO 포트 인터페이스
│   ├── service/                 # 인가된 Confluence 비즈니스 로직
│   ├── adapters/                # Casbin, SSO JWT, Confluence/IAM HTTP 클라이언트, 설정
│   ├── mcp/                     # MCPServer 툴 정의 및 ContextVar 신원 바인딩
│   └── http/                    # FastAPI 앱 (/mcp 마운트, 인증 미들웨어, REST API)
│
└── test_infra/                  # [2] 테스트·시뮬레이션·Mock 인프라
    ├── mocks/                   # MockIAMClient, MockConfluenceClient
    ├── simulator/               # 5단계 흐름 시뮬레이터 및 웹 대시보드 (index.html)
    └── tests/                   # Pytest 통합 테스트 (conftest.py, test_confused_deputy.py)
```

---

## 2. 실행 및 테스트 방법

```powershell
# 1. 테스트 실행
.\.venv\Scripts\pytest.exe -v

# 2. 서버 실행 (MCP 엔드포인트: /mcp, 시각화 대시보드: /)
.\.venv\Scripts\uvicorn.exe mcp_server.http.app:app --reload --port 8000
```
