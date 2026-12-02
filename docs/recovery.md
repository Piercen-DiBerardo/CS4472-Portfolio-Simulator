# Durable redundancy and interrupted-request recovery

This implementation addresses the official brief's optional questions about minimizing data loss and managing queued/in-process requests. It adds durable registry records, recoverable analysis jobs, and consistent backup/restore tooling. It retains the primary/backup discovery design and all financial calculation rules.

## Registry data recovery

Each registry commits its own registrations, lease deadlines, renewals and deletions to a transactional database before acknowledging a mutation. Local runs use separate SQLite files. Docker Compose gives each registry its own named volume. PostgreSQL is supported for cloud deployments; separate backing stores or genuinely highly available managed infrastructure are needed to avoid introducing a common storage failure point.

Running services still publish independently to both registries. Failure of one subscriber does not stop publication to the other. On restart, a registry immediately recovers records whose original deadlines have not expired. It does not grant old records a fresh lease, so restoring a backup cannot keep stopped services discoverable indefinitely. New live renewals continue rebuilding current inventory. Databases do not establish synchronous consensus between the registries; transient differences remain possible until renewals or expiry converge.

Lease times use persisted wall-clock deadlines, not process-relative monotonic values. Deployment hosts must have synchronized clocks. Graceful removal is durably committed when the registry is reachable. A crashed process's entry expires after 12 seconds by default, and the consumer refresh adds up to another five seconds.

## Queued and in-process analysis

The main Next.js interface now uses the durable job API:

1. Before making a submission, the browser saves an idempotency key, a private job-access token, and the submitted inputs in session storage.
2. The selected service commits the queued request and dataset hash before returning an accepted receipt.
3. A worker transactionally claims the request with an expiring ownership lease.
4. During execution, a separate guard renews that lease. Successful results and validation errors are committed before the client receives them through polling.
5. If the worker dies, another worker can reclaim the job once the lease expires. The default lease is 30 seconds. PostgreSQL replicas use row locks with `SKIP LOCKED`; SQLite uses immediate write transactions.
6. Each claim has a distinct ownership token. An old worker cannot renew or commit after its lease expires or another worker takes over. This prevents late stale results overwriting the recovered result.
7. The client resumes an accepted receipt after a page refresh. If the original POST reply was lost, it resubmits with the same idempotency key and private token and receives the original job instead of creating another one.

This is **at-least-once execution with idempotent submission and fenced result commits**, not an exactly-once execution guarantee. Recomputing these pure historical analyses does not place a trade or modify a financial account. Unexpected execution failures are retried with bounded backoff, at most three attempts. Validation errors are terminal and preserve the original field messages. A dataset-version change produces an explicit error rather than silently recomputing against different prices.

Polling tolerates temporary network/storage failures and tries available replicas of the same service. After two minutes it stops waiting actively and leaves the private receipt in session storage, allowing the user to return to that service or refresh to resume. Switching services pauses local monitoring but does not cancel accepted server work. Refreshing preserves recovery within the same browser tab; closing the tab or clearing session storage can remove the only access token. There are no user accounts or cross-device job history.

## Privacy, retention and limits

Job access requires a 256-bit token supplied in `X-Job-Token`. Tokens never appear in URLs, job IDs, logs, or database plaintext; the database stores only their SHA256 digests. A job ID alone cannot retrieve a request or result. Duplicate idempotency keys must match both the private token and original request/dataset fingerprint. Each service's namespace prevents another analytical service reading its jobs even when a shared database is used.

Completed/failed results are available for 24 hours by default (`JOB_RETENTION`), then are inaccessible and removed on subsequent queue maintenance. Unfinished work is preserved until it can complete or exhaust attempts. Admission is bounded at 1,000 pending jobs and 5,000 total retained records per service; new submissions are refused rather than deleting someone else's unexpired result. Database failure returns a retryable error rather than acknowledging work that was never stored. Input sizes, server-side validation, and CORS restrictions continue to apply.

Only the durable API has these request-recovery guarantees. `POST /api/analyze` remains as the original synchronous endpoint for compatibility and direct performance/reference tests. A client using that synchronous endpoint must handle its own interrupted requests. The standalone JSON form also remains synchronous.

## Local and container state

Process-based local runs store state under `data/private/state/<component>-<port>/state.sqlite`. The state directory and all provider downloads remain ignored by Git. SQLite uses WAL and `synchronous=FULL` so acknowledged commits are flushed before success is reported. Database files have private permissions.

Compose mounts a separate named volume at `/app/state` for both registries and each of S1–S5. A normal restart, container replacement, or `docker compose down` preserves those volumes. Removing volumes explicitly destroys their live state, so retain external backups for recovery from storage loss. A local replica pair must not use unrelated SQLite files if it is expected to recover the same jobs; use a shared PostgreSQL database for that service's replicas.

If an older local stack is still running, stop it and restart it using the README command so the new job endpoints and workers are loaded. No API key changes or additional provider downloads are needed.

## Backup and restore

Use SQLite's online backup API rather than copying a live `.sqlite` file without its WAL:

```sh
.venv/bin/python tools/state_backup.py backup \
  --source data/private/state/registry-8100/state.sqlite \
  --destination data/private/backups/registry-primary.sqlite
```

Run equivalent backups for the backup registry and each service's state file. Use a new destination filename for each backup; the tool refuses to overwrite an existing file. Keep scheduled copies off the original host/volume if protection against host/storage loss is required. Encrypt backups and restrict access because job inputs and results are included.

Restore to a new file, with the component stopped:

```sh
.venv/bin/python tools/state_backup.py restore \
  --source data/private/backups/registry-primary.sqlite \
  --destination data/private/restored-primary/state.sqlite
```

Then start that component with `STATE_DIR` pointing to the restored directory. Both source and destination are integrity-checked. The source is unchanged. For analytical-service state, queued work resumes, interrupted claims expire and are retried, and completed results remain available within their original retention period.

Restoring an older backup can lose newer accepted requests/results and briefly reveal an older still-unexpired registry entry. Recovery-point loss is bounded by backup frequency and backing-storage durability; there is no claim of zero data loss after total storage destruction.

For PostgreSQL, configure managed automated backups and point-in-time recovery or use the provider's supported `pg_dump`/`pg_restore` procedures. The application does not provision a managed database or assume container files survive a cloud replacement.

## Cloud setup

Copy `deploy/databases.env.example` to the ignored `.env.databases` file and configure PostgreSQL URLs for the primary registry, backup registry and analytical services. Supply one shared database per replicated analytical service; optional `S1_DATABASE_URL` through `S5_DATABASE_URL` override the common analysis database. Table keys isolate service records, but a shared backing cluster is still a shared failure dependency. Use managed HA storage and independent registry failure domains for stronger availability.

The Code Engine deployment script injects each URL through a private server-side secret. It refuses `--apply` unless cloud PostgreSQL URLs have been configured for every backend component. Credentials are never added to Next.js or printed in the dry run. S3's two instances coordinate work using the same service queue, so a surviving replica can reclaim work from a failed one.

## Recovery verification

The suite tests committed registry restart, deletion persistence, expired-record filtering after restore, queued/result restart, real killed-worker recovery, stale-owner fencing, duplicate submission, capability authorization, dataset-version mismatch, bounded retry, retention/capacity, and independent-replica claims. The same claim/queue tests run against SQLite and PostgreSQL.

```sh
.venv/bin/python -m pytest -q
npm --prefix frontend test
.venv/bin/python tools/test_postgres_recovery.py
.venv/bin/python tools/test_container_recovery.py --image portfolio-lab-backend-recovery
```

The PostgreSQL command creates an isolated temporary database container, runs the full Python suite, and removes that container. The container-replacement command verifies saved registry records/deletions and queued/completed analyses across fresh application containers sharing only a disposable test volume, then removes that volume. It does not use or modify a production database. GitHub Actions also supplies an isolated PostgreSQL service.

Cloud deployment, managed-database HA/backups, full-year data, and the workbook's target-environment load/deployment timing still require operational configuration and evidence.
