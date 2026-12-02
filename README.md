# Portfolio Lab

A Next.js and Python implementation of Group 15's Portfolio Simulator. Five independent analytical services, two service registries, and a consumer demonstrate runtime discovery, service removal, automatic discovery failover, and fault isolation.

Application data must be real Alpha Vantage daily closing prices. There is no demo-data fallback. Automated tests use isolated synthetic inputs; these are not loaded by the application.

## Languages and components

| Component | Implementation |
| --- | --- |
| Consumer and analysis interface | Next.js App Router, React, TypeScript, CSS |
| S1–S5 | Python, Flask, Gunicorn, HTTP/JSON |
| Primary and backup registries | Python, Flask, durable lease records and authenticated publication |
| Data importer, tests and deployment tooling | Python |
| Containers | Docker and Docker Compose; IBM Code Engine deployment script |

## Configure your Alpha Vantage key

1. Obtain your own key at [Alpha Vantage](https://www.alphavantage.co/support/#api-key).
2. Open a terminal in the `portfolio-simulator` project folder.

3. On a fresh checkout, copy `.env.example` to `.env` and replace `REGISTRY_TOKEN` with a random secret of at least 24 characters. In `.env`, set:

   ```dotenv
   ALPHA_VANTAGE_API_KEY=your_actual_key_here
   ```

   Alternatively, run `python3 tools/configure_key.py` to enter the key invisibly. It writes a private local `.env` file. Do not paste your key into chat, source files, the frontend, or a GitHub issue. `.env` and downloaded data are ignored by Git. Next.js never receives this key.

4. Download the selected 2025 daily snapshot:

   ```sh
   python3 tools/snapshot.py fetch --year 2025 --currency USD \
     --symbols AAPL MSFT IBM GOOGL AMZN META NVDA JPM JNJ XOM \
     --output data/private/prices.csv
   ```

   This command reads the key from local `.env` or the environment. It downloads raw daily closes, filters to 2025, validates observations, and writes a CSV plus a SHA256 manifest. No key is printed or stored in the snapshot. All services use the same snapshot rather than making live provider requests during analysis.

**Provider access matters:** Alpha Vantage's current `TIME_SERIES_DAILY` full-history option requires premium access. A free key's compact response contains only the latest 100 observations and cannot supply calendar year 2025. Do not purchase access solely because this code requests it: an instructor-provided Alpha Vantage export or an educational access arrangement is also suitable. The importer reports unavailable/limited responses as errors rather than treating them as prices. See [official API documentation](https://www.alphavantage.co/documentation/) and [support](https://www.alphavantage.co/support/).

If you already have Alpha Vantage downloads, import them without any API key:

```sh
python3 tools/snapshot.py import --year 2025 --currency USD \
  --input AAPL=/path/to/AAPL.json --input MSFT=/path/to/MSFT.csv \
  --output data/private/prices.csv
```

Repeat `--input SYMBOL=path` for each file, ideally all ten stocks for the QR workload. JSON `Time Series (Daily)` and CSV `timestamp,close,...` formats are supported. The importer selects raw `4. close`, not adjusted close. Currency is declared explicitly because the daily endpoint does not establish a stock's trading currency; the selected ten are US-listed USD securities.

The default importer guards against partial-year history using a minimum of 200 observations and coverage near the beginning/end of the selected year. This is a completeness check, not an invented exchange calendar. `--allow-partial` explicitly permits shorter history, but that is unsuitable for verifying the full-year workload. No missing price is filled.

### Test with a free key and recent real prices

If full history is unavailable, you can explicitly test the application with the recent 100-observation daily endpoint. For the current 2026 calendar year:

```sh
.venv/bin/python tools/snapshot.py fetch --year 2026 --currency USD --symbols AAPL MSFT IBM GOOGL AMZN META NVDA JPM JNJ XOM --outputsize compact --allow-partial --output data/private/prices.csv
```

This is genuine Alpha Vantage price data, not synthetic or demo data. The snapshot records that partial-year history was explicitly allowed. The UI's catalog supplies the available dates; use those dates rather than 2025 when analyzing this snapshot. This is suitable for trying the application but does not meet the full-year dataset or full-year QR workload. Imported full-year history is still needed for final project verification.

If the provider does not return daily history, the importer shows the actual provider JSON message, HTTP status when available, and any supplied retry/reset headers. API keys are redacted. It does not guess which limit was reached or invent a reset time. HTTP error bodies are also displayed rather than being hidden as generic network failures. Provider requests consume your allowance.

Each successful stock download is now saved immediately in the ignored `data/private/alpha-cache/` folder. If a later stock hits a limit, rerun the same command after the allowance resets: previously saved stocks are reused without another API call. The completed application snapshot is written only after every selected stock is available. Earlier runs made before caching was added cannot recover partial downloads. Cached history stays fixed until you explicitly pass `--refresh`, which consumes new provider requests.

Uncached requests are spaced 13 seconds apart by default. This is a conservative local pacing choice, not a claim about your account's exact limit. You can explicitly adjust it with `--request-interval`. Cache hits do not wait or consume a request. The importer does not automatically retry rejected requests.

## Run locally

Requires Python 3.12+ and Node.js 20.9+ (Node 22 recommended). Docker is optional for the process-based local setup.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
cd frontend
npm ci
npm run build
cd ..
.venv/bin/python tools/run_local.py --with-frontend --production
```

Open [Portfolio Lab](http://localhost:3000). For frontend development, omit `--production`. Ctrl-C stops all processes and deregisters services before stopping the registries. Logs are under `test-results/local-logs/`.

Accepted analysis jobs and registry records are saved in private local databases. The main interface resumes interrupted analysis after a service restart or page refresh. See [durable recovery](docs/recovery.md) for semantics, retention, backup/restore and cloud setup.

The **System availability** panel shows all five service registrations, instance counts, the current discovery route, registry failover, and the last discovery check. It refreshes every five seconds independently of toolkit search. Expand **Endpoints & recovery policy** for standalone service links and lease/recovery details. A current registration is evidence of a valid heartbeat lease, not a successful calculation health check. If both registries fail, statuses become unknown; the panel does not claim every service is down. The backup is marked unchecked until fallback actually uses it.

The runner refuses to start analytical services until a real snapshot exists. It does not fall back to artificial prices. On this laptop dependencies have already been installed; repeat installation on a fresh checkout.

| Component | Local address |
| --- | --- |
| Next.js consumer | http://localhost:3000 |
| Primary registry | http://localhost:8100/api/services |
| Backup registry | http://localhost:8101/api/services |
| S1 Portfolio Builder | http://localhost:8201 |
| S2 Portfolio Performance | http://localhost:8202 |
| S3 Portfolio Risk Analyzer | http://localhost:8203 |
| S4 Stock Correlation Analyzer | http://localhost:8204 |
| S5 Diversification Analyzer | http://localhost:8205 |

Each service root has a standalone JSON form. Every service exposes its own stock catalog and accepts its own inputs; none calls another analytical service.

## Run with Docker

After importing real data and configuring `.env`, start Docker Desktop, then:

```sh
docker compose up --build -d
docker compose ps
```

The build embeds the same immutable snapshot into independently runnable backend containers. Private provider downloads other than the selected CSV/manifest are excluded from the build context. Containers run as non-root users. No registry token is included in the browser bundle or image; Compose injects it at runtime.

Runtime lifecycle exercises:

```sh
docker compose stop s5
# S1–S4 continue; S5 disappears from discovery.
docker compose start s5
docker compose stop registry-primary
# The consumer automatically uses the backup registry.
docker compose start registry-primary
# Live services repopulate its records on their next heartbeat.
```

Graceful shutdown deregisters immediately. A crash without deregistration expires after at most 12 seconds from its last accepted heartbeat. The consumer polls discovery every 5 seconds; allow up to 17 seconds for a crashed service to disappear from an already-open page. A failed API request reports the unavailable service rather than silently manufacturing results.

Registry and analysis state persists in separate named volumes. Use `docker compose down` to stop this stack while retaining those volumes. Removing volumes deletes live recovery state; keep external backups as described in the recovery guide. Do not run the process-based runner and Compose on the same ports at the same time.

## Tests and verification

```sh
.venv/bin/python -m pytest -q
cd frontend
npm test
npm run build
```

The Python suite includes independent Decimal reference calculations, S1 output interoperability, error aggregation, invalid/missing dates, constant returns, drawdown tie rules, invalid-price filtering, snapshot integrity, authenticated registry mutation, concurrent real HTTP requests, lease expiry, and recovery. HTTP integration tests open temporary loopback ports.

After real data is loaded and the full stack is running:

```sh
.venv/bin/python tools/verify_deployment.py --consumer http://localhost:3000 \
  --label "Local process deployment; one S3 instance"
```

The script measures 100 valid requests per workbook workload, including S3's 25-user case, and writes timings and pass/fail results. It rejects synthetic data. It does not prove cloud performance, the two-instance S3 requirement, invalid-request timing, or redeployment duration by itself. Those checks must be run in the target environment with recorded sizing and failure exercises.

## Cloud deployment

See [IBM Code Engine setup](docs/cloud-deployment.md). It includes image builds, registry secrets, the deployment script, the two-instance S3 setting, and post-deployment verification. No cloud account is configured by this repository. Publishing this folder to GitHub alone does not deploy the services.

## Architecture and contracts

- [Architecture and course alignment](docs/architecture.md)
- [HTTP and portfolio contracts](docs/api.md)
- [Durable redundancy and request recovery](docs/recovery.md)
- [Requirement coverage and verification limits](docs/verification.md)

This is a hypothetical price-only buy-and-hold simulator. It excludes fees, taxes, dividends, rebalancing, and currency conversion. There are no user accounts or real trades. Accepted analysis inputs and results are stored privately for recovery; completed/failed results expire after 24 hours by default. There is no account-based portfolio library.
