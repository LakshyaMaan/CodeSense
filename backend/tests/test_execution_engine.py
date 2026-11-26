import uuid
import pytest
from httpx import AsyncClient
from app.services.docker_runner import execution_service


@pytest.mark.asyncio
async def test_basic_execution_print():
    code = "print('Hello from CodeSense Sandbox!')"
    result = await execution_service.execute_code(source_code=code)
    assert result.status == "SUCCESS"
    assert result.exit_code == 0
    assert "Hello from CodeSense Sandbox!" in result.stdout
    assert result.stderr == ""
    assert result.oom_killed is False
    assert result.timed_out is False


@pytest.mark.asyncio
async def test_basic_arithmetic():
    code = "print(2 + 2 * 10)"
    result = await execution_service.execute_code(source_code=code)
    assert result.status == "SUCCESS"
    assert result.exit_code == 0
    assert result.stdout.strip() == "22"


@pytest.mark.asyncio
async def test_functions_and_variables():
    code = """
def factorial(n):
    return 1 if n <= 1 else n * factorial(n - 1)

print('Result:', factorial(5))
"""
    result = await execution_service.execute_code(source_code=code)
    assert result.status == "SUCCESS"
    assert result.exit_code == 0
    assert "Result: 120" in result.stdout


@pytest.mark.asyncio
async def test_multiline_stdout():
    code = """
for i in range(5):
    print(f"Line {i}")
"""
    result = await execution_service.execute_code(source_code=code)
    assert result.status == "SUCCESS"
    assert result.exit_code == 0
    assert "Line 0" in result.stdout
    assert "Line 4" in result.stdout


@pytest.mark.asyncio
async def test_stdout_stderr_separation():
    code = """
import sys
sys.stdout.write("Standard Output Line\\n")
sys.stderr.write("Standard Error Line\\n")
"""
    result = await execution_service.execute_code(source_code=code)
    assert result.status == "SUCCESS"
    assert result.exit_code == 0
    assert "Standard Output Line" in result.stdout
    assert "Standard Error Line" in result.stderr


@pytest.mark.asyncio
async def test_syntax_error():
    code = "def invalid_syntax(: pass"
    result = await execution_service.execute_code(source_code=code)
    assert result.status == "RUNTIME_ERROR"
    assert result.exit_code != 0
    assert "SyntaxError" in result.stderr


@pytest.mark.asyncio
async def test_runtime_exception():
    code = """
def divide(a, b):
    return a / b

divide(10, 0)
"""
    result = await execution_service.execute_code(source_code=code)
    assert result.status == "RUNTIME_ERROR"
    assert result.exit_code != 0
    assert "ZeroDivisionError: division by zero" in result.stderr
    assert "/tmp/submission.py" in result.stderr


@pytest.mark.asyncio
async def test_empty_source_execution():
    code = ""
    result = await execution_service.execute_code(source_code=code)
    assert result.status == "SUCCESS"
    assert result.exit_code == 0
    assert result.stdout == ""
    assert result.stderr == ""


@pytest.mark.asyncio
async def test_timeout_supervision():
    # Infinite loop should be caught by supervisor soft timeout
    code = """
import time
while True:
    time.sleep(0.1)
"""
    # Use shorter timeout for fast test execution
    result = await execution_service.execute_code(source_code=code, timeout_seconds=1.5)
    assert result.status == "TIMEOUT"
    assert result.timed_out is True
    assert result.oom_killed is False
    assert "Execution timed out" in result.stderr


@pytest.mark.asyncio
async def test_oom_enforcement():
    # Allocate 300MB in a 256MB container
    code = """
b = bytearray(300 * 1024 * 1024)
print('Allocated')
"""
    result = await execution_service.execute_code(source_code=code, memory_limit="256m")
    assert result.status == "OOM"
    assert result.oom_killed is True
    assert result.exit_code == 137
    assert "OOMKilled" in result.stderr


@pytest.mark.asyncio
async def test_unknown_termination_classification():
    # Unit classification test: exit 137 without OOM and without timeout
    status = execution_service._classify_execution(exit_code=137, oom_killed=False, timed_out=False)
    assert status == "UNKNOWN_TERMINATION"

    # Status with OOM
    status_oom = execution_service._classify_execution(exit_code=137, oom_killed=True, timed_out=False)
    assert status_oom == "OOM"

    # Status with timeout
    status_timeout = execution_service._classify_execution(exit_code=137, oom_killed=False, timed_out=True)
    assert status_timeout == "TIMEOUT"


@pytest.mark.asyncio
async def test_output_truncation_64kb():
    code = """
print('X' * 80000)
"""
    result = await execution_service.execute_code(source_code=code)
    assert result.is_truncated is True
    assert "[Output truncated at 64KB limit]" in result.stdout
    # Length of stdout before message should not exceed 65,536 bytes
    assert len(result.stdout.encode("utf-8")) <= 65536 + 100


@pytest.mark.asyncio
async def test_security_network_disabled():
    code = """
import socket
try:
    s = socket.create_connection(('1.1.1.1', 80), timeout=1.0)
    print('NETWORK_VULNERABLE')
except Exception as e:
    print(f'NETWORK_BLOCKED: {type(e).__name__}')
"""
    result = await execution_service.execute_code(source_code=code)
    assert result.status == "SUCCESS"
    assert "NETWORK_BLOCKED" in result.stdout
    assert "NETWORK_VULNERABLE" not in result.stdout


@pytest.mark.asyncio
async def test_security_readonly_rootfs():
    code = """
try:
    with open('/root/test_exploit.txt', 'w') as f:
        f.write('malicious')
    print('WRITE_SUCCESS')
except OSError as e:
    print(f'ROOTFS_READONLY: {type(e).__name__}')
"""
    result = await execution_service.execute_code(source_code=code)
    assert result.status == "SUCCESS"
    assert "ROOTFS_READONLY" in result.stdout
    assert "WRITE_SUCCESS" not in result.stdout


@pytest.mark.asyncio
async def test_security_nonroot_user():
    code = """
import os
print(f"UID={os.getuid()};GID={os.getgid()}")
"""
    result = await execution_service.execute_code(source_code=code)
    assert result.status == "SUCCESS"
    assert "UID=1000;GID=1000" in result.stdout


@pytest.mark.asyncio
async def test_security_no_docker_socket():
    code = """
import os
print('DOCKER_SOCKET_EXISTS:', os.path.exists('/var/run/docker.sock'))
"""
    result = await execution_service.execute_code(source_code=code)
    assert result.status == "SUCCESS"
    assert "DOCKER_SOCKET_EXISTS: False" in result.stdout


@pytest.mark.asyncio
async def test_security_tmpfs_bounded():
    code = """
import os
# Check /tmp is writable for non-root runner user
with open('/tmp/test_scratch.txt', 'w') as f:
    f.write('ok')
print('TMPFS_WRITABLE: True')
"""
    result = await execution_service.execute_code(source_code=code)
    assert result.status == "SUCCESS"
    assert "TMPFS_WRITABLE: True" in result.stdout


# --- API Endpoint Integration Tests ---


@pytest.mark.asyncio
async def test_api_execute_inline_code(client: AsyncClient):
    payload = {
        "source_code": "print('API Execution Test')\n",
        "language_version": "Python 3.10",
    }
    response = await client.post(
        "/api/v1/execute",
        json=payload,
        headers={"host": "127.0.0.1:8000"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "SUCCESS"
    assert data["exit_code"] == 0
    assert "API Execution Test" in data["stdout"]
    assert "id" in data
    assert "submission_id" in data


@pytest.mark.asyncio
async def test_api_execute_runtime_error_returns_200(client: AsyncClient):
    payload = {
        "source_code": "print(10 / 0)\n",
    }
    response = await client.post(
        "/api/v1/execute",
        json=payload,
        headers={"host": "127.0.0.1:8000"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "RUNTIME_ERROR"
    assert data["exit_code"] != 0
    assert "ZeroDivisionError" in data["stderr"]


@pytest.mark.asyncio
async def test_api_execute_with_submission_id(client: AsyncClient):
    # 1. Create submission
    sub_res = await client.post(
        "/api/v1/submissions",
        json={"source_code": "print('From Submission ID')", "language_version": "Python 3.10"},
        headers={"host": "127.0.0.1:8000"},
    )
    assert sub_res.status_code == 201
    sub_id = sub_res.json()["id"]

    # 2. Execute by submission_id
    exec_res = await client.post(
        "/api/v1/execute",
        json={"submission_id": sub_id},
        headers={"host": "127.0.0.1:8000"},
    )
    assert exec_res.status_code == 200
    data = exec_res.json()
    assert data["status"] == "SUCCESS"
    assert "From Submission ID" in data["stdout"]
    assert data["submission_id"] == sub_id


@pytest.mark.asyncio
async def test_api_execute_not_found_submission_rfc9457(client: AsyncClient):
    bad_id = str(uuid.uuid4())
    res = await client.post(
        "/api/v1/execute",
        json={"submission_id": bad_id},
        headers={"host": "127.0.0.1:8000"},
    )
    assert res.status_code == 404
    assert res.headers["content-type"] == "application/problem+json"
    data = res.json()
    assert data["title"] == "Resource Not Found"


@pytest.mark.asyncio
async def test_api_get_execution_by_id_and_history(client: AsyncClient):
    # 1. Run execution
    post_res = await client.post(
        "/api/v1/execute",
        json={"source_code": "print('History check')"},
        headers={"host": "127.0.0.1:8000"},
    )
    assert post_res.status_code == 200
    exec_id = post_res.json()["id"]

    # 2. Query by ID
    get_res = await client.get(
        f"/api/v1/execution/{exec_id}",
        headers={"host": "127.0.0.1:8000"},
    )
    assert get_res.status_code == 200
    assert get_res.json()["id"] == exec_id
    assert "History check" in get_res.json()["stdout"]

    # 3. Query history
    hist_res = await client.get(
        "/api/v1/execution/history",
        headers={"host": "127.0.0.1:8000"},
    )
    assert hist_res.status_code == 200
    assert isinstance(hist_res.json(), list)
    assert len(hist_res.json()) >= 1
