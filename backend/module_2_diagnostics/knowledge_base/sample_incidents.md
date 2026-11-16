# SRE Incident Knowledge Base & Standard Operating Procedures

## Incident Pattern: OOMKilled / Memory Exhaustion
- **Alert Target:** `ContainerHighMemory`
- **Error Signatures:** `OutOfMemoryError`, `OOMKilled`, `MemoryLimitExceeded`, `java.lang.OutOfMemoryError`, `Memory allocation failed`
- **Root Cause Analysis:** Container memory consumption breached assigned cgroup limits due to memory leaks, unoptimized queries loading large datasets into RAM, or missing memory heap limits (`-Xmx`).
- **Remediation Plan:**
  - Action Type: `RESTART_CONTAINER`
  - Secondary Action: Scale container RAM limit or optimize heap allocations.
  - Verification: Monitor RSS memory usage post-restart.

## Incident Pattern: CPU Throttling / Infinite Loop
- **Alert Target:** `ContainerCPUThrottling`
- **Error Signatures:** `ThreadLockupException`, `CPU quota exceeded`, `Process throttled`, `Infinite loop detected in worker`
- **Root Cause Analysis:** Worker thread entered a deadlocked state or an unbounded recursive loop, consuming 100% of allocated CPU quota shares.
- **Remediation Plan:**
  - Action Type: `RESTART_CONTAINER`
  - Secondary Action: Inspect thread dump logs and profile top consuming functions.
  - Verification: Observe CPU throttling periods metric drops back to `< 5%`.

## Incident Pattern: CrashLoopBackOff / Database Connection Exhaustion
- **Alert Target:** `ContainerCrashLoop`
- **Error Signatures:** `ConnectionPoolExhausted`, `OperationalError: DB connection timed out`, `Fatal Exception on Startup`, `CrashLoopBackOff`
- **Root Cause Analysis:** Application fails to acquire database connection pool slots upon container boot or encounters an unhandled runtime crash during initialization.
- **Remediation Plan:**
  - Action Type: `RESTART_CONTAINER`
  - Secondary Action: Reset database connection pool bounds or restart downstream DB instance.
  - Verification: Check container health check endpoint `/health` for HTTP 200 responses.