# Service contracts

All services use HTTP/JSON and UTF-8. Each analytical service owns these endpoints:

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Process health and unique instance ID |
| `GET /` | Standalone service form |
| `GET /api/info` | Service identity and dataset provenance |
| `GET /api/stocks` | Symbols, recorded first/last dates, usable-price counts, dataset manifest |
| `POST /api/analyze` | Original synchronous calculation |
| `POST /api/jobs` | Durably accept an idempotent analysis request |
| `GET /api/jobs/<job_id>` | Retrieve private job status/result |

The same image is configured separately with `COMPONENT=s1` through `s5`. Each process exposes only its selected analysis. Reusing build-time source does not create runtime service-to-service calls.

## Portfolio input

Input weights have an explicit unit. Field names are case-sensitive. Symbols must exactly match the catalog; inputs are not silently corrected.

```json
{
  "portfolio": {
    "weight_unit": "percent",
    "currency": "USD",
    "capital": 10000,
    "holdings": [
      {"symbol": "AAPL", "weight": 60},
      {"symbol": "MSFT", "weight": 40}
    ]
  },
  "start": "2025-01-01",
  "end": "2025-12-31"
}
```

S1 and S5 do not require dates. S5 does not require capital. S1, S2, and S3 require finite positive capital. A JSON number is required for each numeric input; booleans and numeric strings are rejected. Holdings must be distinct, supported, and nonempty. Each percentage is in `(0,100]`, and the total must be within 0.01 percentage points of 100. Accepted weights are normalized by their total. A technical resource limit of 100 holdings applies; the promised QR workload is up to ten holdings.

S1 returns `result.portfolio` in this normalized format:

```json
{
  "schema_version": 1,
  "weight_unit": "fraction",
  "currency": "USD",
  "capital": 10000,
  "holdings": [
    {"symbol": "AAPL", "weight": 0.6, "initial_amount": 6000},
    {"symbol": "MSFT", "weight": 0.4, "initial_amount": 4000}
  ]
}
```

S2, S3, and S5 accept this object unchanged as their `portfolio` field. Fraction inputs have the equivalent total tolerance of 0.0001. Redundant `initial_amount` values, if supplied, must agree with capital and normalized weights; clients cannot override the calculation through them. No service requires S1 to be online.

## Historical calculations

S2 and S3 accept `portfolio`, `start`, and `end`. Dates are strict `YYYY-MM-DD`, and `start < end`. Common positive finite closing-price dates inside the inclusive range are used. There is no interpolation, forward filling, or rebalancing. Fractional units are bought on the first common date and then held. Results report the actual period, number of price dates, and number of return observations.

- S2 requires at least two price dates. It returns values by date, simple returns between consecutive common dates, final value, gain/loss, and cumulative return.
- S3 requires at least three price dates. It returns sample standard deviation of portfolio simple returns (n−1), annualization by √252, drawdowns as `1 − value / previous_running_maximum`, and maximum drawdown with peak/trough dates. Strict comparisons retain the earliest peak and trough when ties occur. When maximum drawdown is zero, both dates are the first price date.
- Missing trading dates can mean a reported consecutive-common-date return spans more than one market session. This behavior follows the common-date rule in PR1; the 252-day annualization remains the specified assumption.

S4 receives stock symbols instead of a portfolio:

```json
{"symbols": ["AAPL", "MSFT"], "start": "2025-01-01", "end": "2025-12-31"}
```

It requires 2–100 distinct supported symbols and at least three common price dates. It returns a symmetric Pearson matrix with symbol labels and common return count. Zero-return-variance pairs, including diagonals, are `null`, with explanations in `undefined`. Defined diagonals equal 1. Decimal price ratios are calculated before conversion to floats so exact constant decimal returns are not mistaken for varying returns due to binary division noise.

S5 returns holding count, largest normalized weight and all ties, concentration `Σw²`, effective holdings `1/Σw²`, baseline `1/N`, and concentration minus that baseline. Results explicitly refer to initial allocations. They do not incorporate correlation or sector risk.

## Response envelope

```json
{"service_id": "s2", "result": {}, "dataset": {"source": "Alpha Vantage TIME_SERIES_DAILY", "year": 2025, "currency": "USD", "sha256": "..."}}
```

Money remains in currency units. Returns, volatilities, drawdowns, weights, and concentration are fractions. The UI formats them for display; API values are not rounded to display precision.

Validation failures use HTTP 422 and a stable error shape:

```json
{"error": {"code": "invalid_input", "message": "Please check the highlighted inputs.", "fields": [{"field": "portfolio.capital", "message": "Enter a positive, finite investment amount."}]}}
```

S1 collects independent field errors in one response. Historical services report input or insufficient-data errors. Malformed JSON receives 400, unsupported content type 415, oversized requests 413, and unknown routes 404. Request bodies are limited to 128 KiB. Unexpected errors are logged server-side with a generic 500 response; no stack traces or secrets are sent to the client. Extreme numeric inputs that exceed the calculation range are rejected with 422.

## Registry contract

`GET /api/services?q=portfolio` performs case-insensitive substring search over service ID, title, and description. Empty search returns all live services, ordered by ID. Each result includes `service_id`, `name`, `description`, `url`, `urls`, and `instance_count`. Multiple replicas of a service are grouped without discarding their URLs.

`PUT /api/instances` registers or renews an instance lease. Its body contains `instance_id`, `service_id`, `name`, `description`, and public HTTP(S) `url`. `DELETE /api/instances/<instance_id>` removes it idempotently. Both mutation endpoints require `Authorization: Bearer <REGISTRY_TOKEN>`. The token belongs to trusted services and administrators and is never used by the browser. Reads are public.

Lease expiry is 12 seconds by default. Services independently publish to both registries every 3 seconds; each publisher operation has a 1-second network timeout. Registries do not fetch submitted URLs, eliminating a registry-side arbitrary-URL probe path. Browser service access is restricted by each service's CORS allowlist.

The Next.js server's `GET /api/discovery` reads from the configured primary and tries the backup after a timeout, non-success response, or invalid JSON/schema. Each attempt has a 1.2-second timeout. The browser polls discovery every five seconds. A successful empty primary response is authoritative; it is not treated as a failure. After a primary restart, persisted unexpired records are immediately available; expired records require a live renewal. Analysis inputs and results are held in each analytical service's durable job store, not in the registry. Registry leases themselves now persist in transactional storage.

## Durable job contract

`POST /api/jobs` accepts the same JSON body as `/api/analyze`. Supply a unique 8–128 character `Idempotency-Key` (letters, digits, underscores, hyphens) and a cryptographically random 64-hex-character `X-Job-Token`. A committed request returns HTTP 202 with `job_id` and status. Resubmitting the same key, token, inputs and dataset returns the same job; conflicting reuse returns 409. A missing/invalid token returns 401. A full or unavailable queue returns retryable 503; no acceptance is reported before commit.

`GET /api/jobs/<job_id>` requires the same `X-Job-Token` header. Invalid IDs, wrong tokens, unavailable or expired records all return the same 404 shape. Status is `queued`, `running`, `completed` or `failed`. Completed/failed records include `response` (the original result/error envelope) and `response_status`. A failed job may therefore be retrieved with HTTP 200 while its stored calculation outcome has status 422 or 503. The client must inspect job status and stored response status.

Results are retained for 24 hours by default, unfinished work is recovered by expiring worker leases, and pure calculations may run more than once. See [recovery semantics](recovery.md). Only this durable API has server-side interrupted-request recovery; the synchronous API remains compatible.
