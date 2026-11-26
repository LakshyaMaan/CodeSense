import asyncio
import base64
import json
import logging
import os
import tempfile
import time
import uuid
from decimal import Decimal
from typing import Dict, Optional, Tuple
from dataclasses import dataclass

from app.core.config import settings

logger = logging.getLogger("codesense.execution")


@dataclass
class DockerExecutionResult:
    execution_id: uuid.UUID
    status: str
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: Decimal
    is_truncated: bool
    oom_killed: bool
    timed_out: bool
    container_id: Optional[str] = None


class DockerExecutionService:
    def __init__(self):
        self._semaphore = asyncio.Semaphore(settings.MAX_CONCURRENT_CONTAINERS)
        self.image_name = settings.DOCKER_RUNNER_IMAGE
        self.output_limit = settings.EXECUTION_OUTPUT_LIMIT_BYTES
        self.soft_timeout = settings.EXECUTION_TIMEOUT_SOFT_SECONDS
        self.hard_timeout = settings.EXECUTION_TIMEOUT_HARD_SECONDS
        self.grace_period = max(0.1, self.hard_timeout - self.soft_timeout)

    async def execute_code(
        self,
        source_code: str,
        stdin_data: str = "",
        timeout_seconds: Optional[float] = None,
        memory_limit: Optional[str] = None,
        cpu_quota: Optional[float] = None,
        execution_id: Optional[uuid.UUID] = None,
    ) -> DockerExecutionResult:
        entry_cmd = "os.execv('/usr/local/bin/python3', ['python3', '-u', '/tmp/submission.py'])"
        return await self._execute_container_bundle(
            files={"/tmp/submission.py": source_code},
            entry_cmd=entry_cmd,
            stdin_data=stdin_data,
            timeout_seconds=timeout_seconds,
            memory_limit=memory_limit,
            cpu_quota=cpu_quota,
            execution_id=execution_id,
        )

    async def execute_pytest_bundle(
        self,
        submission_code: str,
        test_code: str,
        timeout_seconds: Optional[float] = None,
        memory_limit: Optional[str] = None,
        cpu_quota: Optional[float] = None,
        execution_id: Optional[uuid.UUID] = None,
    ) -> DockerExecutionResult:
        runner_script = (
            "import base64, os, sys, pytest\n"
            "sys.dont_write_bytecode = True\n"
            "sys.path.insert(0, '/tmp')\n"
            "rc = 1\n"
            "try:\n"
            "    rc = int(pytest.main([\n"
            "        '/tmp/test_suite.py',\n"
            "        '-p', 'no:cacheprovider',\n"
            "        '--junitxml=/tmp/junit.xml',\n"
            "        '-v',\n"
            "        '--tb=short',\n"
            "    ]))\n"
            "finally:\n"
            "    if os.path.exists('/tmp/junit.xml'):\n"
            "        with open('/tmp/junit.xml', 'rb') as jf:\n"
            "            xml_b64 = base64.b64encode(jf.read()).decode('ascii')\n"
            "        sys.stdout.write('\\n__CODESENSE_JUNIT_B64_START__' + xml_b64 + '__CODESENSE_JUNIT_B64_END__\\n')\n"
            "        sys.stdout.flush()\n"
            "sys.exit(rc)\n"
        )
        entry_cmd = "os.execv('/usr/local/bin/python3', ['python3', '-u', '/tmp/_codesense_run_tests.py'])"
        return await self._execute_container_bundle(
            files={
                "/tmp/submission.py": submission_code,
                "/tmp/test_suite.py": test_code,
                "/tmp/_codesense_run_tests.py": runner_script,
            },
            entry_cmd=entry_cmd,
            stdin_data="",
            timeout_seconds=timeout_seconds,
            memory_limit=memory_limit,
            cpu_quota=cpu_quota,
            execution_id=execution_id,
        )

    async def _execute_container_bundle(
        self,
        files: Dict[str, str],
        entry_cmd: str,
        stdin_data: str = "",
        timeout_seconds: Optional[float] = None,
        memory_limit: Optional[str] = None,
        cpu_quota: Optional[float] = None,
        execution_id: Optional[uuid.UUID] = None,
    ) -> DockerExecutionResult:
        if execution_id is None:
            execution_id = uuid.uuid4()

        soft_limit = timeout_seconds if timeout_seconds is not None else self.soft_timeout
        mem_limit = memory_limit if memory_limit is not None else settings.EXECUTION_MEMORY_LIMIT
        cpu_limit = cpu_quota if cpu_quota is not None else settings.EXECUTION_CPU_QUOTA

        container_name = f"codesense-exec-{execution_id.hex[:12]}"
        env_file_path: Optional[str] = None

        async with self._semaphore:
            t0 = time.monotonic()
            timed_out = False
            oom_killed = False
            exit_code = -1
            stdout_str = ""
            stderr_str = ""
            is_truncated = False
            container_id: Optional[str] = None

            try:
                # 1. Prepare isolated environment file with base64 encoded file bundle
                b64_map = {
                    path: base64.b64encode(content.encode("utf-8")).decode("ascii")
                    for path, content in files.items()
                }
                b64_bundle = base64.b64encode(json.dumps(b64_map).encode("utf-8")).decode("ascii")
                with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".env") as f:
                    f.write(f"PYBUNDLE={b64_bundle}\n")
                    env_file_path = f.name

                # Extract bundle files into /tmp, purge PYBUNDLE from env, then invoke target command
                bootstrap_cmd = (
                    "import os, json, base64; "
                    "_b = json.loads(base64.b64decode(os.environ['PYBUNDLE']).decode('utf-8')); "
                    "del os.environ['PYBUNDLE']; "
                    "[open(p, 'wb').write(base64.b64decode(v)) for p, v in _b.items()]; "
                    f"{entry_cmd}"
                )

                # 2. Construct fixed security configuration
                docker_cmd = [
                    "docker",
                    "run",
                    "-i",
                    "--name",
                    container_name,
                    "--network",
                    "none",
                    "--read-only",
                    "--cap-drop",
                    "ALL",
                    "--user",
                    "1000:1000",
                    "--pids-limit",
                    str(settings.EXECUTION_PIDS_LIMIT),
                    "--cpus",
                    str(cpu_limit),
                    "--memory",
                    mem_limit,
                    "--memory-swap",
                    mem_limit,
                    "--tmpfs",
                    f"/tmp:rw,noexec,nosuid,nodev,size={settings.EXECUTION_TMPFS_LIMIT}",
                    "--security-opt",
                    "no-new-privileges:true",
                    "--label",
                    "app=codesense",
                    "--label",
                    "component=runner",
                    "--label",
                    f"execution_id={execution_id}",
                    "--env-file",
                    env_file_path,
                    self.image_name,
                    "python3",
                    "-u",
                    "-c",
                    bootstrap_cmd,
                ]

                # 3. Spawn container process
                proc = await asyncio.create_subprocess_exec(
                    *docker_cmd,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )

                # 4. Stream stdin if provided
                stdin_bytes = stdin_data.encode("utf-8") if stdin_data else None

                # 5. Two-Stage Supervisor Timer
                try:
                    # Phase 1: Normal execution up to soft timeout
                    stdout_raw, stderr_raw = await asyncio.wait_for(
                        proc.communicate(input=stdin_bytes),
                        timeout=soft_limit,
                    )
                    exit_code = proc.returncode if proc.returncode is not None else 0
                except asyncio.TimeoutError:
                    timed_out = True
                    logger.warning(
                        "Supervisor soft timeout triggered at %ss for container %s. Sending SIGTERM.",
                        soft_limit,
                        container_name,
                    )
                    # Send SIGTERM for graceful shutdown
                    await self._send_docker_signal(container_name, "SIGTERM")

                    try:
                        # Phase 2: Grace period up to hard deadline (500ms)
                        stdout_raw, stderr_raw = await asyncio.wait_for(
                            proc.communicate(),
                            timeout=self.grace_period,
                        )
                        exit_code = proc.returncode if proc.returncode is not None else 143
                    except asyncio.TimeoutError:
                        logger.warning(
                            "Supervisor hard deadline exceeded for container %s. Sending SIGKILL.",
                            container_name,
                        )
                        # Absolute hard deadline exceeded: Send SIGKILL
                        await self._send_docker_signal(container_name, "SIGKILL")
                        try:
                            stdout_raw, stderr_raw = await asyncio.wait_for(
                                proc.communicate(),
                                timeout=2.0,
                            )
                        except Exception:
                            stdout_raw, stderr_raw = b"", b""
                        exit_code = 137

                # 6. Query container inspection metadata for OOM detection
                inspect_info = await self._inspect_container(container_name)
                if inspect_info:
                    container_id = inspect_info.get("id")
                    state = inspect_info.get("state", {})
                    oom_killed = state.get("OOMKilled", False)
                    inspected_exit_code = state.get("ExitCode")
                    if inspected_exit_code is not None and exit_code in (-1, 0, 137, 143):
                        exit_code = inspected_exit_code

                # 7. Decode and enforce 64KB output limits
                stdout_str, stdout_trunc = self._truncate_stream(stdout_raw)
                stderr_str, stderr_trunc = self._truncate_stream(stderr_raw)
                is_truncated = stdout_trunc or stderr_trunc

            except Exception as e:
                logger.error("Error executing container %s: %s", container_name, e, exc_info=True)
                stderr_str = f"Container execution error: {str(e)}"
                exit_code = -1
            finally:
                # 8. Guaranteed container and temporary resource cleanup
                await self._cleanup_container(container_name)
                if env_file_path and os.path.exists(env_file_path):
                    try:
                        os.unlink(env_file_path)
                    except OSError:
                        pass

            duration = Decimal(str(round((time.monotonic() - t0) * 1000, 2)))

            # 9. Deterministic Result Classification
            status = self._classify_execution(
                exit_code=exit_code,
                oom_killed=oom_killed,
                timed_out=timed_out,
            )

            # Prepend diagnostic messages for terminal display clarity
            if status == "OOM":
                diagnostic = "Execution halted: Process exceeded the 256MB memory limit (OOMKilled).\n"
                stderr_str = diagnostic + (stderr_str if stderr_str else "")
            elif status == "TIMEOUT":
                diagnostic = f"Execution timed out: Exceeded {soft_limit}s execution limit (terminated at supervisor deadline).\n"
                stderr_str = diagnostic + (stderr_str if stderr_str else "")
            elif status == "UNKNOWN_TERMINATION":
                diagnostic = (
                    "Execution halted unexpectedly (Exit code 137): Process was terminated by an external SIGKILL signal. "
                    "Neither cgroup OOM nor supervisor timeout was reported.\n"
                )
                stderr_str = diagnostic + (stderr_str if stderr_str else "")

            return DockerExecutionResult(
                execution_id=execution_id,
                status=status,
                exit_code=exit_code,
                stdout=stdout_str,
                stderr=stderr_str,
                duration_ms=duration,
                is_truncated=is_truncated,
                oom_killed=oom_killed,
                timed_out=timed_out,
                container_id=container_id,
            )

    def _truncate_stream(self, raw_bytes: bytes) -> Tuple[str, bool]:
        if not raw_bytes:
            return "", False
        is_trunc = False
        if len(raw_bytes) > self.output_limit:
            raw_bytes = raw_bytes[: self.output_limit]
            is_trunc = True
        decoded = raw_bytes.decode("utf-8", errors="replace")
        if is_trunc:
            decoded += "\n[Output truncated at 64KB limit]\n"
        return decoded, is_trunc

    def _classify_execution(self, exit_code: int, oom_killed: bool, timed_out: bool) -> str:
        if oom_killed:
            return "OOM"
        if timed_out:
            return "TIMEOUT"
        if exit_code == 137:
            # Exit code 137 without OOM metadata or supervisor timeout
            return "UNKNOWN_TERMINATION"
        if exit_code != 0:
            return "RUNTIME_ERROR"
        return "SUCCESS"

    async def _send_docker_signal(self, container_name: str, sig: str) -> None:
        try:
            cmd = ["docker", "kill", f"--signal={sig}", container_name]
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await asyncio.wait_for(proc.wait(), timeout=3.0)
        except Exception as e:
            logger.debug("Signal %s to %s failed: %s", sig, container_name, e)

    async def _inspect_container(self, container_name: str) -> Optional[dict]:
        try:
            cmd = ["docker", "inspect", container_name]
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            out, _ = await asyncio.wait_for(proc.communicate(), timeout=3.0)
            if proc.returncode == 0 and out:
                data = json.loads(out.decode("utf-8"))
                if data and isinstance(data, list):
                    item = data[0]
                    return {
                        "id": item.get("Id", "")[:12],
                        "state": item.get("State", {}),
                    }
        except Exception as e:
            logger.debug("Inspect %s failed: %s", container_name, e)
        return None

    async def _cleanup_container(self, container_name: str) -> None:
        try:
            cmd = ["docker", "rm", "-f", container_name]
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await asyncio.wait_for(proc.wait(), timeout=5.0)
        except Exception as e:
            logger.debug("Cleanup for %s failed: %s", container_name, e)


execution_service = DockerExecutionService()
