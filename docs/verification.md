# Requirement coverage and verification status

The implementation covers the five services and registry infrastructure. The required automatic primary-to-backup registry failover is implemented and tested locally. Overall specification compliance remains incomplete until cloud deployment, full-year market data, and deployment-dependent acceptance checks are completed.

## Current compliance review on 10 November 2026

The official brief's mandatory architecture requirements are: at least five independently deployable services, a searchable registry and GUI consumer, runtime registration/removal without interrupting other services, cloud deployment, and automatic redirection to a backup registry. The source implements these mechanisms and supplies cloud deployment configuration, but cloud execution has not been demonstrated in this work. Option A describes a year of stock data; the currently imported genuine Alpha Vantage snapshot contains 100 observations for each of ten stocks in 2026 and explicitly permits partial-year history. It does not establish full-year compliance.

The current suite passes **86 Python tests** with both SQLite and an isolated PostgreSQL database, plus **11 frontend tests**. These cover registry failover, persisted records/deletions, recovery after a real worker process is killed, ownership fencing, concurrent replica claims, private job access, idempotency, retries and retention/capacity. The frontend production build and TypeScript checks pass. No external provider requests were needed.

The optional data-recovery and queued/in-process-request mechanisms are now implemented. Both registries persist lease state and receive independent renewals. The main interface uses committed job receipts and resumes interrupted monitoring; workers recover abandoned claims. Consistent SQLite backup/restore tooling, persistent Compose volumes and cloud PostgreSQL configuration are supplied. See [recovery guarantees and operational limits](recovery.md). There is no exactly-once execution or zero-data-loss guarantee after total storage loss. Managed HA databases and off-host backups must be configured; local processes on one laptop do not protect against laptop failure.

Failure detection uses lease renewals rather than active HTTP checks of every analytical endpoint. It detects stopped publishers/processes, but a functioning heartbeat thread does not prove that the analytical handler is responsive. Graceful shutdown attempts deregistration; abrupt termination becomes undiscoverable after lease expiry (12 seconds by default), with up to another five seconds for the consumer's next directory refresh.

The supplied Code Engine script configures two S3 instances behind the platform application URL. That configuration is not evidence that the one-/two-instance load targets have passed. Those tests, full-year numerical checks and timed independent redeployment still require recorded execution in the target environment. The implementation is currently restricted to the five defined service types; provisioning/removal of those services is dynamic, while introducing an unrelated sixth service type would require extending its contracts and consumer.

## Functional coverage

| Requirement IDs | Implementation | Checks |
| --- | --- | --- |
| S1-FR1 | Per-service stock catalog with recorded date ranges | Catalog/date assertion and snapshot tests |
| S1-FR2–FR4 | Server-side symbols, allocation and capital validation | Duplicate, unsupported, malformed, nonfinite, rounding tolerance and multiple-error cases |
| S1-FR5 | Normalized versioned portfolio with initial amounts | Exact S1 output and unchanged S2/S3/S5 input contract test |
| S2-FR1 | Shared validation, inclusive common dates, minimum two | Missing dates, invalid range and insufficient-data tests |
| S2-FR2–FR4 | Fractional buy-and-hold values, simple returns, summary | Five independent Decimal reference portfolios |
| S2-FR5 | Actual date range/count, currency/basis and structured errors | Response/reference tests and API error tests |
| S3-FR1–FR3 | Same domain history model; minimum three; sample/annualized volatility | Five independent references and minimum-date cases |
| S3-FR4–FR5 | Running-peak drawdowns, maximum, earliest ties, zero-drawdown dates | Independent drawdown series, equal peak and constant-value tests |
| S4-FR1–FR2 | Distinct symbol validation, inclusive common dates, three-price minimum | Unsupported/duplicate inputs; aligned reference samples |
| S4-FR3–FR5 | Pearson matrix, undefined zero variance, labels and period | Five reference stock sets, exact constant returns, flat prices, symmetry and bounds |
| S5-FR1–FR2 | Shared rules, largest holding and ties | Normalized contract, capital-optional and equal-weight tests |
| S5-FR3–FR5 | Concentration, effective count and equal-weight comparison | Five independent Decimal allocation references |

## Quality and architecture coverage

| Requirement | Evidence available | Verification still needed |
| --- | --- | --- |
| S1-QR1 | Threaded API; timing tool supplied | 100 mixed valid/invalid requests, 20 concurrent, 95 within 300 ms in target environment |
| S1-QR2 | Multiple errors returned together with field names/messages | Human usability review of messages |
| S1-QR3 | Unchanged normalized object accepted by S2/S3/S5 | Repeat with selected market-data symbols |
| S2-QR1, S3-QR1, S4-QR1, S5-QR1 | HTTP concurrency tests and deployment measurement tool | Full-year ten-stock workload on target deployment |
| S2-QR2 | Independent Decimal money/return references within workbook tolerances | Same references using actual imported prices; spreadsheet cross-check if required |
| S2-QR3 | Every service exercised alone over real HTTP without other analytical services | Stop each other deployed service in turn; 20 valid S2 requests each time |
| S3-QR2 | Volatility/drawdown references and exact tie dates | Reference comparison with real data |
| S3-QR3 | Stateless calculations; unique per-process registration; two-instance Code Engine settings | 25-user one-/two-instance runs and exact date/result consistency |
| S4-QR2–QR3 | Numeric reference, zero-variance and invalid-input checks | Actual data plus independent spreadsheet CORREL comparison |
| S5-QR2 | Independent concentration reference cases | Actual portfolio input comparison |
| S5-QR3 | Independent containers and registration lifecycle | Timed build-to-registration deployment ≤10 min while other services serve valid requests |
| ASR1 | Lease renewal, explicit removal, crash expiry and independent HTTP service tests | Cloud deprovision/reprovision exercise |
| ASR2 | Consumer fallback, HTTP timeout/recovery tests, independent publication and registry reconstruction tests | Cloud primary outage while adding/removing a service |
| ASR3 | Separate configured service instances, standalone input/pages, canonical contract | Deployed independence evidence |
| ASR4 | Local immutable data, threaded handlers, per-container S3 scaling configuration | Target response-time and concurrency results |
| ASR5 | Per-snapshot hash verification and provenance in every response | Confirm all cloud services report the same real-data hash |

## Test boundaries

Current verification: 86 Python tests and 11 frontend tests pass. The PostgreSQL test runner provisions and removes an isolated database; the suite also exercises SQLite. The Next.js production build passes. Container replacement checks cover durable registry registration/removal and queued/completed real-data analysis using a disposable persistent volume. All five services were exercised over local HTTP using the actual imported snapshot through the frontend's durable client; each result exactly matched its synchronous calculation (`test-results/durable-live-check.json`). A complete target-cloud acceptance exercise remains outstanding.

Python tests use small synthetic fixtures solely to establish known expected results. These are not application demo data. No provider calls or keys are required for the test suite. HTTP tests create isolated loopback servers; the normal application refuses to start without its real snapshot.

Next.js tests cover durable receipt submission/resumption, lost replies, replica fallback, validation errors and storage failure, plus malformed/unsafe registry responses, complete outage, automatic fallback, a real HTTP primary failure and recovery, and an unresponsive-primary timeout. The production build runs TypeScript checking. The interface was initially inspected locally before the user rejected demo application data; that snapshot was removed and the application stopped. Do not treat that earlier inspection as real-data end-to-end verification.

Docker's test target runs the same backend checks on Python 3.12. The frontend image runs discovery tests and the production build. Runtime backend images require a real CSV and matching manifest. No missing-data fallback is supplied.

## Outstanding configuration

1. Obtain/import a full year of raw daily history for the selected USD stocks, or obtain explicit agreement to change that dataset scope. The key and recent partial-year snapshot are already configured.
2. Complete a final browser acceptance walkthrough. All five real-data APIs now pass an end-to-end durable-client comparison; earlier visual browser checks covered S1–S4.
3. Configure cloud access/private image registry and execute the supplied deployment/failure procedures.
4. Record full-year workloads, one-/two-instance S3 scaling, required numerical comparisons, and independent redeployment duration against the workbook criteria.
5. Confirm the private GitHub repository and group collaboration arrangements required by the brief; local source files alone do not demonstrate those arrangements.

Do not mark deployment-dependent QRs as passed solely because the corresponding code or test tool exists.
