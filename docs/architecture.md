# Architecture and course alignment

The architecture prioritizes dynamic independent services and registry availability, as required by the official brief and PR1. The frontend is Next.js/TypeScript, agreed with the user; the services retain PR1's Python direction. Flask is the HTTP adapter, not the frontend framework.

## Runtime structure

```mermaid
flowchart LR
    User[Browser / Next.js views] --> Consumer[Next.js discovery adapter]
    Consumer -->|primary read; 1.2s timeout| Primary[Primary registry]
    Consumer -->|automatic fallback read| Backup[Backup registry]
    User -->|HTTP/JSON to discovered URLs| Services[Independent S1 S2 S3 S4 S5]
    Services -->|authenticated lease publication| Primary
    Services -->|independent authenticated lease publication| Backup
    Snapshot[Same versioned read-only price snapshot] -. bundled at build time .-> Services
    Provider[Alpha Vantage] -->|explicit offline import| Snapshot
```

The Next.js consumer discovers service URLs. The browser calls those URLs directly. Next.js is not a mandatory intermediary for analysis: every service also has a standalone page and API. There are no runtime analytical service chains and no mutable market-price database. Registries and recoverable analysis jobs use transactional state stores.

## Module structure

- `domain.py`: validation, canonical portfolio model, common-date calculations, and mathematical outputs. No HTTP or registry imports.
- `dataset.py`: immutable snapshot loading, provenance/hash checks, recorded-date catalog, valid-price filtering.
- `app.py`: Flask controllers, error translation, service identity, CORS, registry routes, and service-specific dispatch.
- `registry.py`: durable lease inventory and grouping/search.
- `storage.py`: transactional SQLite/PostgreSQL persistence.
- `jobs.py`: idempotent submissions, expiring worker claims, fenced results and bounded retries.
- `lifecycle.py`: lifecycle publication, concurrent renewal to independent registry subscribers, graceful deregistration.
- Next.js `PortfolioLab.tsx`: views and interaction state; separate discovery adapter on the Next.js server. Financial calculations remain in Python.
- `tools/`: local orchestration, provider acquisition/import, configuration, and deployment measurement.

The monorepository shares source at build time. A service deploys the common versioned domain code with its own container. Updating shared code requires explicitly rebuilding affected services; it does not force a synchronized runtime deployment. This is a deliberate simplicity/modifiability trade-off.

## Registry availability decision

Services are publishers of their own current registrations. Both registries subscribe through independent HTTP lease-renewal requests. This is a small lifecycle publication/subscription arrangement, not an AMQP message broker. It avoids an active primary being the only writer of backup state. One failed registry does not prevent the other from receiving registrations, removals, or renewals.

Registries persist registrations and absolute lease deadlines before acknowledging changes. A restart recovers unexpired records; expired records remain undiscoverable. Live instances continue renewing independently. Graceful shutdown commits removal to both registries when reachable. Transactions coordinate concurrent operations.

The design applies availability tactics from Chapter 4: heartbeat monitoring, redundant discovery components, failure detection via timeouts, and reconstitution after restart. Replication costs duplicate renewal traffic and two running registry instances. Transient partial failures can produce different registry views for at most a lease period. There is no consensus leader election or guarantee against network-partition inconsistency between the independent registries. These are documented limits rather than hidden assumptions.

The two registries are separate applications with separate namespaces. The supplied deployment keeps each at one platform instance; PostgreSQL permits multiple processes to share a registry inventory transactionally. Analytical services can run multiple instances; each process gets a unique ID and renews independently. The platform can give multiple S3 instances one load-balanced URL, and registry search reports the instance count. A failing replica expires while live replicas remain discoverable.

## Service lifecycle

```mermaid
sequenceDiagram
    participant S as Analytical service
    participant P as Primary registry
    participant B as Backup registry
    participant C as Consumer
    S->>P: Renew lease with metadata
    S->>B: Renew lease independently
    C->>P: Search
    P--xC: Connection failure / timeout
    C->>B: Search automatically
    B-->>C: Live service URLs
    Note over S,B: Renew every 3s; expire after 12s without renewal
    S->>P: Graceful deregistration
    S->>B: Graceful deregistration
```

The consumer checks the primary on each discovery request and therefore automatically returns to it after recovery. A restarted registry recovers still-valid leases; an empty successful response remains authoritative. The main interface submits durable jobs and resumes polling after interruption. Workers reclaim expired claims, and private idempotency receipts prevent duplicate submissions. Pure calculations may execute more than once; ownership fencing protects committed results. The standalone synchronous API retains its original interrupted-request behavior. See [recovery semantics](recovery.md).

## Course concepts and implementation evidence

| Topic | Concrete application |
| --- | --- |
| Chapter 3 quality attributes | Workbook workloads and accuracy tolerances become explicit tests, not vague claims. |
| Chapter 4 availability | Redundant registries, renewal/expiry, timeout fallback, independent service deployment, recovery tests. |
| Chapter 8 modifiability | Cohesive services, canonical contracts, pure domain modules, separate UI and deployment configuration. |
| Chapter 9 performance | Local data loaded once per process, common-date intersections, bounded request sizes, threaded request handling, two-instance S3 cloud configuration. |
| Chapter 10 safety | No real trades or physical actuation. Numeric/input sanity checks and explained undefined results avoid misleading output; no unsupported safety-critical claims. |
| Chapter 13 usability | MVC-style separation of input handling, financial model, and rendered views; clear validation feedback; charts with accessible table alternatives. |
| Chapter 19 ASRs | Registry availability and service independence receive explicit architecture decisions and early failure tests. |
| Chapter 20 ADD | Requirements drive concrete responsibilities, interfaces, choices and verification; failed checks refine the design before completion. |

Framework-specific React architecture is not claimed to be a literal textbook MVC implementation. The separation of model, view, and controller responsibilities is the relevant course principle. Unneeded patterns such as map-reduce, service mesh, and memento were not added merely because they appeared in readings.

## Data and trust boundaries

Alpha Vantage keys exist only in local ignored configuration used for acquisition. Analytical requests never contact the provider. An imported snapshot is validated and hashed; all services include its version and provenance in results. Raw provider downloads and local keys are not committed. Domain rules are enforced on the server, regardless of browser validation.

Registry mutation uses one shared server secret. Holders are trusted to administer the project inventory; this is not tenant isolation or per-service authorization. The educational calculations have no user accounts. Durable jobs retain submitted inputs/results for 24 hours by default and require a private capability token; only its digest is stored. Tokens are excluded from URLs. CORS allowlists restrict browser origins; they are not a substitute for authentication. TLS should terminate at the cloud platform.

## Deployment allocation

Eight applications: Next.js consumer, primary registry, backup registry, and S1–S5. IBM Code Engine configuration keeps all components warm for heartbeat processing, fixes each registry at one instance, and runs S3 at two instances for the scaling scenario. Cloud backends require configured PostgreSQL stores; replicas of each analytical service share its durable queue. Local SQLite files and Compose volumes support restart recovery. Managed database redundancy, backups and independent failure domains require operational configuration.

Local tests demonstrate behavior under local conditions. Cloud resource limits, billing/access, actual provider data, and real deployment performance remain environment-dependent and must be verified after configuration.
