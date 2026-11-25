# DOCKER EXECUTION ENGINE ARCHITECTURE AND SANDBOX SECURITY DESIGN

**Document ID:** ARCH-003  
**Project:** CodeSense — A Generative AI-Based Intelligent Code Review, Debugging and Explanation Assistant  
**Author:** Senior Software Architect, Database Architect & Backend Systems Designer  
**Status:** Approved Architectural Baseline  
**Phase:** Phase 02 — System Architecture and Database Design  
**Date:** 2026-11-25  

---

## 1. Executive Summary & Sandboxing Purpose

CodeSense enables developers and students to run arbitrary, untrusted Python scripts and automated Pytest test suites. Because user-supplied code may contain bugs, infinite loops, memory leaks, fork bombs, or malicious exploits, execution must take place in an isolated, multi-layered sandbox environment.

The CodeSense execution architecture employs ephemeral Docker containers running the official CPython 3.10+ runtime under strict Linux kernel security primitives (cgroups v2, namespaces, seccomp, dropped capabilities). This specification details the execution supervisor, lifecycle controls, timeout policies, OOM classification, concurrency throttling, and a comprehensive threat model.

---

## 2. Sandbox Security Configuration Baseline

Every execution container is instantiated with an immutable set of security and resource flags:

```bash
docker run --rm \
  --name "codesense-exec-${EXECUTION_ID}" \
  --network none \
  --read-only \
  --cap-drop ALL \
  --user 1000:1000 \
  --pids-limit 32 \
  --cpus 0.5 \
  --memory 256m \
  --memory-swap 256m \
  --ipc none \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=32m \
  --security-opt no-new-privileges:true \
  codesense-runner:latest \
  python3 -u /tmp/script.py
```

### Table 2.1: Sandbox Security Control Matrix

| Parameter / Flag | Approved Value | Security Rationale & Enforcement Mechanism |
|---|---|---|
| **Network Isolation** | `--network none` | Completely severs external network access. The container retains its local loopback interface (`lo` / `127.0.0.1` for intra-container IPC if needed), but has no external network interfaces, routes, or default gateway. Prevents outbound socket exfiltration, reverse shells, local network scanning, or external API abuse. |
| **Root Filesystem** | `--read-only` | Mounts the container root filesystem as strictly read-only. Prevents malware persistence, system binary tampering, package installation, or modification of Python standard libraries. |
| **Linux Capabilities** | `--cap-drop ALL` | Drops all kernel capabilities (including `CAP_NET_ADMIN`, `CAP_SYS_ADMIN`, `CAP_DAC_OVERRIDE`). Prevents root escalation, raw socket manipulation, and mount namespace tampering. |
| **User Identity** | `--user 1000:1000` | Forces execution under an unprivileged user (`runner`) and group (`runner`). Even if an escape flaw existed in CPython, the process possesses zero root privileges inside or outside the container. |
| **Privilege Escalation** | `--security-opt no-new-privileges:true` | Prevents the process or child processes from gaining additional privileges via `setuid` or `setgid` binaries. |
| **Process Count Cap** | `--pids-limit 32` | Limits the container cgroup to a maximum of 32 concurrent processes/threads. Neutralizes fork bombs (`while True: os.fork()`) and thread-exhaustion attacks. |
| **CPU Quota** | `--cpus 0.5` | Allocates at most 50% of one physical CPU core (50,000 $\mu\text{s}$ per 100,000 $\mu\text{s}$ cgroup period). Prevents CPU starvation of the host system. |
| **Memory Limit** | `--memory 256m --memory-swap 256m` | Restricts physical RAM to 256 MB and disables additional swap space. Triggers Linux kernel OOM Killer immediately upon memory exhaustion. |
| **Temporary Filesystem** | `--tmpfs /tmp:rw,noexec,nosuid,nodev,size=32m` | Provides a strictly bounded 32 MB in-memory `/tmp` mount for Python temporary files. Mounted with `noexec` (blocks binary execution from `/tmp`), `nosuid` (blocks setuid), and `nodev` (blocks device file creation). |
| **IPC Isolation** | `--ipc none` | Isolates Inter-Process Communication namespaces, preventing shared memory inspection or manipulation between containers or with the host. |
| **Stream Limits** | Capped at 64 KB each | Bounded stream consumers truncate `stdout` and `stderr` streams at 64 KB to defend against infinite print loops and memory flooding. |
| **Container Cleanup** | `--rm` + Supervisor Hook | Automatically purges container state upon termination. The supervisor enforces a guaranteed fallback `docker rm -f` hook on timeout or crash. |

---

## 3. Two-Stage Execution Timeout & Termination Policy

Execution duration is governed by a strict, two-stage supervisor timer:

```mermaid
flowchart LR
    Start([Process Started]) --> T0["t = 0.0s\nExecution Active\nSupervisor Timer Running"]
    T0 --> RunCheck{"Process Complete\nbefore 5.0s?"}
    
    RunCheck -- Yes --> CleanExit["t < 5.0s\nNormal Termination\nParse stdout/stderr"]
    RunCheck -- No --> SoftTimeout["t = 5.0s\nSoft Timeout Triggered\nSupervisor issues SIGTERM"]
    
    SoftTimeout --> GracePeriod["t = 5.0s to 5.5s\n500ms Termination Grace Period\nProcess handles SIGTERM"]
    GracePeriod --> GraceCheck{"Process Exited\nduring Grace?"}
    
    GraceCheck -- Yes --> GracefulExit["t <= 5.5s\nTerminated gracefully after SIGTERM\nStatus: TIMEOUT"]
    GraceCheck -- No --> HardDeadline["t = 5.5s\nHard Deadline Exceeded\nSupervisor issues SIGKILL"]
    
    HardDeadline --> ForceKilled["Process Forcefully Killed\nContainer destroyed\nStatus: TIMEOUT"]
```

### Detailed Timeout Semantics:
1. **$t = 0.0\text{s}$ (Launch):** The execution container starts, and an asynchronous supervisor timer task begins ticking in FastAPI.
2. **$t = 5.0\text{s}$ (Soft Timeout):** If the process has not completed within 5.0 seconds, the supervisor sends `SIGTERM` (`kill -15`) to the root process in the container. This informs the Python runtime to flush open buffers and initiate clean shutdown.
3. **$t = 5.0\text{s} \text{ to } 5.5\text{s}$ (Termination Grace Period):** A 500-millisecond grace window allows cooperative exit.
4. **$t = 5.5\text{s}$ (Absolute Hard Deadline — Only When Necessary):** If and only if the container remains active after the 500ms grace window, the supervisor issues `SIGKILL` (`kill -9`) to forcefully terminate all processes in the container cgroup. If the process terminates cooperatively during the 500ms grace period, `SIGKILL` is not issued.
5. **Post-Termination Cleanup:** The supervisor executes `docker rm -f codesense-exec-${EXECUTION_ID}` to ensure zero orphan containers remain.

---

## 4. Disambiguation of Out-Of-Memory (OOM) vs. Timeout Terminations

In Linux and Docker, a process terminated by `SIGKILL` exits with return code **137** ($128 + 9 = 137$). Because both **supervisor timeouts** (issuing `SIGKILL`) and **kernel OOM events** (issuing `SIGKILL` via the kernel cgroup killer) produce exit code 137, **exit code 137 alone must never be used to classify a failure as an OOM event**.

CodeSense resolves this ambiguity through deterministic Docker container state inspection:

```mermaid
flowchart TD
    Exit137["Container Exits with Code 137"] --> Inspect["Supervisor queries Docker Engine:\ndocker inspect codesense-exec-${ID}"]
    Inspect --> CheckOOM{"State.OOMKilled == true?"}
    
    CheckOOM -- "Yes" --> OOMClass["Classification: OUT_OF_MEMORY\nReason: Process exceeded 256MB cgroup RAM limit.\nAction: Return clear OOM diagnostic message."]
    CheckOOM -- "No" --> CheckTimer{"Supervisor Timer Expired?\n(t >= 5.0s)"}
    
    CheckTimer -- "Yes" --> TimeoutClass["Classification: TIMEOUT\nReason: Wall-clock execution exceeded 5.0s soft / 5.5s hard limit.\nAction: Return clear Timeout diagnostic message."]
    CheckTimer -- "No" --> UnknownKill["Classification: UNKNOWN_TERMINATION\nReason: Exit code 137 occurred, but neither OOMKilled nor supervisor timeout fired.\nAction: Return external termination notice."]
```

### Classification Rules:
- **`State.OOMKilled == true`:** Unambiguously an Out-Of-Memory termination (exit code 137). Return status: `OOM`. Diagnostic: *"Execution halted: Process exceeded the 256MB memory limit (OOMKilled)."*
- **Supervisor Timer Expired ($t \ge 5.0\text{s}$) AND `State.OOMKilled == false`:** Unambiguously a wall-clock timeout (exit code 137 or process killed after grace period). Return status: `TIMEOUT`. Diagnostic: *"Execution timed out: Exceeded 5.0s execution limit (terminated at 5.5s hard deadline)."*
- **Exit Code 137 AND `State.OOMKilled == false` AND Supervisor Timer NOT Expired ($t < 5.0\text{s}$):** Unambiguously an external termination. Return status: `UNKNOWN_TERMINATION`. Diagnostic: *"Execution halted unexpectedly (Exit code 137): Process was terminated by an external SIGKILL signal. Neither cgroup OOM nor supervisor timeout was reported."*
- **Non-Zero Exit Code ($code \ne 137$):** Standard runtime error (e.g., `ZeroDivisionError`, `SyntaxError`, `KeyError`). Return status: `RUNTIME_ERROR` with captured `stderr` traceback.
- **Exit Code $0$:** Clean execution completion. Return status: `SUCCESS` with captured `stdout`.

*Crucial Invariant:* Exit code 137 alone must NEVER be treated as proof of OOM or proof of timeout without verifying Docker container inspection metadata (`State.OOMKilled`) and supervisor timer state.

---

## 5. Execution Supervisor Subsystem Architecture

```mermaid
stateDiagram-v2
    [*] --> Queued : Request received & validated (<=64KB, <=1000 lines)
    Queued --> Initializing : Concurrency Semaphore acquired
    Initializing --> ContainerCreated : Docker API: create container (--network none, --read-only)
    ContainerCreated --> FileInjected : Stream code archive to /tmp/script.py
    FileInjected --> Running : Container started & supervisor timer initiated
    
    Running --> Success : Process exits code 0 before 5.0s
    Running --> RuntimeError : Process exits non-zero before 5.0s
    Running --> SoftTimeoutTriggered : Timer reaches 5.0s
    Running --> OOMTriggered : Kernel cgroup killer fires
    
    SoftTimeoutTriggered --> GracePeriodActive : SIGTERM issued
    GracePeriodActive --> TimeoutResolved : Process exits cleanly <= 5.5s
    GracePeriodActive --> HardDeadlineFired : Timer reaches 5.5s
    HardDeadlineFired --> ForceKilled : SIGKILL issued
    
    OOMTriggered --> ContainerInspected : Inspect State.OOMKilled == true
    TimeoutResolved --> ContainerInspected : Inspect State.OOMKilled == false
    ForceKilled --> ContainerInspected : Inspect State.OOMKilled == false
    Success --> ContainerInspected
    RuntimeError --> ContainerInspected

    ContainerInspected --> ContainerDestroyed : Docker API: rm -f container
    ContainerDestroyed --> Persisting : Write execution_runs record to PostgreSQL
    Persisting --> [*] : Release Semaphore & Return ExecutionResult DTO
```

### 5.1 Communication between FastAPI and Execution Supervisor
- The FastAPI application communicates with the `ExecutionSupervisor` via an asynchronous Python service interface (`IExecutionService`).
- The supervisor utilizes `docker-py` with an underlying Unix domain socket (`/var/run/docker.sock`) connection pool.
- All Docker calls are executed inside non-blocking threads (`asyncio.to_thread`) or native async Docker clients to prevent blocking the FastAPI event loop.

### 5.2 Source File Transfer Mechanics (Zero Host-Volume Mounts)
To prevent host path traversal and arbitrary filesystem tampering, **host directories are never bind-mounted into the execution container**. Instead:
1. The user's Python script is packed into an in-memory tarball archive (`io.BytesIO`).
2. The supervisor uses Docker's `put_archive` API to stream the archive directly into the container's memory-backed `/tmp` directory as `/tmp/script.py`.
3. Execution is launched with `python3 -u /tmp/script.py` (`-u` enforces unbuffered standard I/O).

### 5.3 Output Stream Bounding & Truncation
- As output arrives from the container's `stdout` and `stderr` streams, bounded async readers accumulate bytes into memory.
- A hard threshold of **64 KB ($65,536\text{ bytes}$)** is enforced independently for `stdout` and `stderr`.
- If a stream exceeds 64 KB:
  1. Accumulation stops immediately.
  2. The remaining incoming bytes are discarded.
  3. A truncation indicator is appended: `"\n[Output truncated: Exceeded 64KB maximum buffer limit]"`.
  4. The truncated flag `is_truncated = True` is set in the execution result.

### 5.4 Concurrency Control & Host Protection
- To protect the host CPU and memory from denial-of-service via concurrent execution requests, the supervisor enforces an `asyncio.Semaphore(max_concurrent_executions)`.
- Default pool size: **4 concurrent execution containers** (scalable based on host CPU core count).
- Excess requests queue asynchronously up to a maximum queue depth of 20 requests. If the queue is saturated, incoming requests immediately receive HTTP 429 (Too Many Requests).

### 5.5 Orphan Container Detection and Reaper Daemon
- Although `--rm` automatically removes containers upon exit, network dropouts or supervisor process restarts could leave dangling containers.
- The supervisor tags every launched container with labels:
  - `codesense.managed = "true"`
  - `codesense.execution_id = "<UUID>"`
  - `codesense.created_at = "<UNIX_TIMESTAMP>"`
- A background maintenance reaper executes every 60 seconds:
  - Scans for containers with label `codesense.managed == "true"`.
  - Any container whose age exceeds **30 seconds** is forcefully terminated and purged (`docker rm -f`).

### 5.6 Credential & Host Secret Isolation
- The container launch configuration explicitly sets `environment={}` (empty environment).
- Backend environment variables (`DATABASE_URL`, `POSTGRES_PASSWORD`, `SECRET_KEY`, `OLLAMA_HOST`) are strictly isolated within the FastAPI host process and are never inherited by or forwarded to execution containers.
- User-submitted Python scripts cannot inspect host secrets via `os.environ`.

### 5.7 Docker Daemon Privileged Boundary & Local API Security Architecture

The Docker daemon socket (`/var/run/docker.sock`) represents a critical, root-equivalent security boundary on the host machine. To protect the host operating system and local network from unauthorized access or escalation, the following multi-layered controls are architected:

1. **Restricted Backend Access to Docker Daemon:**
   - The FastAPI backend process communicates with the Docker daemon exclusively via the local Unix domain socket (`/var/run/docker.sock`).
   - The socket file is configured with strict permissions (`0660`, owned by `root:docker`), and the backend runs as a dedicated system user belonging to the `docker` group.
   - The Docker socket is **never exposed over a network TCP port** (`0.0.0.0:2375` or `127.0.0.1:2375` are strictly disabled).
   - The Docker socket is **never mounted or referenced** inside user execution containers. User containers have zero IPC or filesystem paths to reach the Docker API.

2. **Local Application Binding (127.0.0.1 Only):**
   - In accordance with Option A (Single-User Local Application), the FastAPI backend server, PostgreSQL database, and Vite development server bind **strictly to `127.0.0.1` (localhost)** by default.
   - Binding to `0.0.0.0` (all interfaces) is strictly prohibited in default configuration to prevent unauthorized devices on the local area network (LAN/Wi-Fi) from reaching the execution or analysis APIs.

3. **Strict Host and Origin Header Validation:**
   - Inbound HTTP requests and SSE streams are validated against an allowed host whitelist (`Host: localhost`, `Host: 127.0.0.1`).
   - Any request presenting an unrecognized or spoofed `Host` header is rejected immediately with HTTP 400 (Bad Request), neutralizing **DNS rebinding attacks** (where an external malicious website tricks a user's browser into sending requests to localhost).

4. **Restrictive CORS Configuration:**
   - The FastAPI CORS middleware is locked down to explicit local origins: `http://127.0.0.1:5173` and `http://localhost:5173`.
   - Wildcard origins (`*`) and arbitrary external origins are strictly rejected.

5. **Cross-Site Request Forgery (CSRF) Defenses:**
   - All state-changing endpoints (`POST /api/v1/execute`, `POST /api/v1/submissions`, `POST /api/v1/debug`) require a custom application header: `X-CodeSense-Client: WebApp`.
   - Because cross-origin web browsers cannot attach custom HTTP headers without triggering and passing a CORS preflight (`OPTIONS`) check, external malicious websites are prevented from initiating drive-by script execution on the developer's machine.

6. **Host Secret and Credential Isolation:**
   - Database credentials, session secrets, and internal configuration tokens are maintained in host memory and never passed into user execution containers.
   - Execution containers are spawned with an explicitly empty environment (`environment={}`), preventing inspection of host environment variables.

### 5.8 Evaluation of Rootless Docker and Restricted Execution Broker Architectures

Because direct access to `/var/run/docker.sock` provides root-equivalent authority over the host Docker daemon, two advanced isolation architectures were formally evaluated for CodeSense:

#### 1. Rootless Docker Evaluation
- **Concept:** Run the Docker daemon (`dockerd`) and execution containers completely inside an unprivileged user namespace without root privileges (`dockerd-rootless.sh`).
- **Security Assessment:**
  - *Strength:* If a zero-day container breakout occurred or if the Docker daemon had an exploit, the attacker would gain only the unprivileged host user identity (e.g., UID 1001), neutralizing host-level root compromise.
  - *Feasibility for Option A (Local App):* Requires cgroups v2 resource delegation (`systemd` user units) and user namespace mapping (`subuid`/`subgid`). Recommended as an optional hardened deployment configuration on Linux hosts. For standard cross-platform local development (Windows/macOS Docker Desktop, WSL2), standard Docker Desktop already encapsulates containers inside an isolated virtual machine boundary.

#### 2. Restricted Execution Broker Evaluation
- **Concept:** Rather than granting the main FastAPI web application process direct access to `/var/run/docker.sock`, decouple execution into a dedicated, unprivileged local service broker:
  `FastAPI Application Core` $\longrightarrow$ `Local UNIX IPC` $\longrightarrow$ `CodeSense Execution Broker` $\longrightarrow$ `/var/run/docker.sock`.
- **Security Assessment:**
  - *Principle of Least Privilege:* The execution broker exposes a minimal, locked-down RPC interface (e.g., `run_python_script(code: bytes) -> ExecutionResult`). The broker hardcodes all security parameters (`--network none`, `--read-only`, `--cap-drop ALL`, UID 1000, 32 PIDs, 256MB RAM, 5.0s/5.5s timeout).
  - *Containment of Web Vulnerabilities:* Even if a remote code execution vulnerability or malicious dependency compromised the FastAPI web server, the attacker would NOT possess access to the Docker socket. The attacker could only invoke the broker's restricted `run_python_script` method, which executes strictly inside the hardened sandbox container.
  - *Architectural Recommendation:* The CodeSense execution service adapter interface (`IExecutionService`) is specifically designed so that an out-of-process execution broker daemon can be introduced without modifying backend API routes or database models.

---

## 6. Comprehensive Threat Model & Security Boundaries

```mermaid
flowchart TD
    subgraph Attack_Vectors["Potential Attack Vectors on Sandbox"]
        A1["Fork Bomb / Thread Flood\n(os.fork, multiprocessing)"]
        A2["Infinite Loop / CPU Starvation\n(while True: pass)"]
        A3["Memory Flooding\n(a = 'x' * 10**10)"]
        A4["Local Root Privilege Escalation\n(Dirty COW, kernel exploit)"]
        A5["Network Infiltration / Reverse Shell\n(socket.connect, requests)"]
        A6["Host Filesystem Tampering\n(open('/etc/shadow', 'w'))"]
        A7["Output Buffer Flooding\n(while True: print('A'))"]
        A8["Docker Socket Hijacking\n(Connecting to host docker.sock)"]
    end

    subgraph Defense_Mechanisms["Enforced Mitigations"]
        M1["--pids-limit 32\nKernel blocks fork calls beyond 32 processes"]
        M2["--cpus 0.5 + 5.0s Soft / 5.5s Hard Deadline\nCPU throttled, process SIGKILLed"]
        M3["--memory 256m + State.OOMKilled Inspection\nKernel OOM killer terminates process"]
        M4["--cap-drop ALL, UID 1000, no-new-privileges\nZero Linux capabilities, non-root user"]
        M5["--network none\nLoopback only, no external connectivity"]
        M6["--read-only root + tmpfs (noexec, nosuid, nodev)\nDisk writes blocked, binary execution in /tmp blocked"]
        M7["64 KB Bounded Stream Buffer\nExcess output truncated, memory protected"]
        M8["Zero Socket Mounting\ndocker.sock never exposed to container"]
    end

    A1 -.-> M1
    A2 -.-> M2
    A3 -.-> M3
    A4 -.-> M4
    A5 -.-> M5
    A6 -.-> M6
    A7 -.-> M7
    A8 -.-> M8
```

### Table 6.1: Detailed Threat Modeling & Mitigation Analysis

| Threat ID | Threat / Attack Scenario | Potential Impact | Enforced Mitigation | Residual Risk & Operational Assumptions |
|---|---|---|---|---|
| **TH-01** | **Fork Bomb:** User code attempts infinite process creation (`while True: os.fork()`). | Host process table exhaustion, system unresponsiveness. | Container cgroup parameter `--pids-limit 32` halts creation after 32 processes; subsequent forks raise `BlockingIOError`. | **Low:** Bounded strictly to container namespace. Host process table unaffected. |
| **TH-02** | **Infinite Loop:** Script executes non-terminating algorithmic loop (`while True: pass`). | Host core pinned at 100%, thread exhaustion. | `--cpus 0.5` throttles CPU to 50% of 1 core. Supervisor issues `SIGTERM` at 5.0s and `SIGKILL` at 5.5s. | **Zero:** Guaranteed process death at 5.5 seconds. |
| **TH-03** | **Memory Exhaustion:** Script allocates massive multi-gigabyte data structures. | Host system out-of-memory crash, OS thrashing. | Cgroup limit `--memory 256m` and `--memory-swap 256m`. Kernel OOM killer immediately terminates process. | **Low:** Supervisor inspects `State.OOMKilled == true` and reports clean diagnostic. |
| **TH-04** | **Host Filesystem Write:** Code attempts to modify system files (`/etc`, `/usr`, `/app`). | Host system corruption, backdoor installation. | Root filesystem mounted `--read-only`. Temporary filesystem restricted to 32MB in-memory tmpfs. | **Zero:** Write attempts raise `OSError: [Errno 30] Read-only file system`. |
| **TH-05** | **Binary Execution in `/tmp`:** Code downloads or drops a compiled ELF binary and executes it. | Arbitrary binary payload execution. | `/tmp` is mounted with `noexec,nosuid,nodev`. Kernel rejects execution with `Permission denied`. | **Zero:** Binaries in `/tmp` cannot be executed. |
| **TH-06** | **Network Exfiltration:** Script establishes socket connection to external C2 or local network. | Data leakage, internal subnet scanning, SSRF. | Container launched with `--network none`. Retains its local loopback interface (`lo`), but has no external network interfaces, routes, or default gateway. | **Zero External Connectivity:** `socket.socket()` outbound connection attempts raise `OSError: Network is unreachable`. |
| **TH-07** | **Host Secret Theft:** Script attempts to read host environment variables or database credentials. | Compromise of PostgreSQL database or API keys. | Container environment is explicitly initialized empty (`environment={}`). Host environment is never forwarded. | **Zero:** `os.environ` contains only default container paths. |
| **TH-08** | **Docker Socket Abuse:** Code attempts to control Docker daemon via `/var/run/docker.sock`. | Total host takeover, container escape. | `/var/run/docker.sock` is accessible ONLY to trusted FastAPI backend and is **NEVER mounted** into execution containers. | **Zero:** Container process has no socket path or IPC to communicate with Docker daemon. |
| **TH-09** | **Output Stream Flooding:** Script loops printing millions of characters. | Backend memory exhaustion, browser tab crash. | Bounded stream readers cap `stdout` and `stderr` at exactly 64 KB each, truncating further output. | **Zero:** Memory usage bounded strictly to 128 KB total buffers. |
| **TH-10** | **Kernel Zero-Day Escape:** Attacker exploits an unpatched Linux kernel vulnerability. | Potential breakout from container to host OS. | Defense-in-depth: Unprivileged user (UID 1000), `--cap-drop ALL`, `no-new-privileges`, seccomp profile. | **Residual Limitation:** Disclaims mathematical proof against unpatched host kernel-level zero-days. Mitigation relies on keeping host Linux kernel patched and up to date. |

---

## 7. Residual Limitations and Operational Assumptions

In accordance with sound cybersecurity engineering standards, CodeSense explicitly documents the following realistic operational limitations and assumptions:
1. **Host Kernel Integrity:** Container isolation relies on Linux kernel namespaces and cgroups. While multi-layered hardening (`--cap-drop ALL`, `--user 1000:1000`, `no-new-privileges`) severely limits exploit feasibility, containerization does not constitute hardware-level virtualization (such as Firecracker or gVisor). Absolute escape prevention against zero-day host kernel vulnerabilities cannot be mathematically guaranteed.
2. **CPython Version Consistency:** The execution container is pinned to a specific CPython base release (CPython 3.10+). CPython syntax features newer than the container image release will produce syntax errors.
3. **Execution Time Drift:** While soft timeouts are triggered at exactly 5.0 seconds by the supervisor, high host system loads may introduce slight millisecond-level scheduling latency before `SIGKILL` executes at 5.5 seconds.
4. **Offline Limitation & Loopback Semantics:** Because external network connectivity is disabled (`--network none`), Python packages requiring outbound network access (e.g., `requests.get()`, `urllib.request`) will fail with `Network is unreachable` or resolution failure. Localhost socket communication within the container remains functional on the loopback interface (`127.0.0.1`). This is an intended, non-negotiable security boundary.
5. **No Claims of Absolute Security or Guaranteed Privacy:** While the execution sandbox and local application boundary enforce robust defense-in-depth, no software architecture can claim mathematical proof of absolute security or absolute privacy. Isolation boundaries depend on proper host kernel configuration, correct local file permissions, and keeping the host OS and Docker runtime patched against known vulnerabilities.

---

## 8. Verification and Compliance Sign-Off

The Docker Execution Engine Architecture satisfies all Phase 1 requirements (`FR-002`, `FR-003`, `FR-027`, `SEC-01`, `PERF-04`) and adheres strictly to the approved two-stage timeout and OOM classification policies. All subsequent execution engine implementations in Phase 6 derive directly from this document.