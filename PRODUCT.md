# Portfolio Lab

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Group 15's course-project team and the people evaluating or watching its demonstration. Users build hypothetical portfolios, inspect historical analysis, and observe independent services and discovery failover in operation. The primary purpose and audience were confirmed during initialization.

## Product Purpose

Demonstrate the Portfolio Simulator course project through a usable web interface and five independently deployable analytical services. Success means users can find a service, supply valid inputs, understand its results, and demonstrate service discovery, removal, fault isolation, and automatic registry failover with evidence.

## Positioning

The defining mechanism is five independently callable analytical services discovered at runtime through primary and backup registries. The application combines historical portfolio analysis with a visible demonstration of the project's distributed architecture.

## Operating Context

- The Next.js consumer provides service discovery and analysis views. Each analytical service also has its own standalone form and HTTP/JSON API.
- Users can build a portfolio and transfer its canonical representation into supported analyses; analytical services accept their own inputs without calling another analytical service.
- Demonstrations include taking a service offline while others remain usable, and switching discovery automatically to a backup registry.
- All services use the same versioned, read-only snapshot of real Alpha Vantage daily closing prices. Provider acquisition is an explicit offline workflow, separate from analysis.
- Local process and Docker workflows are documented. IBM Code Engine deployment tooling exists; actual cloud deployment and performance require separate verification.

## Capabilities and Constraints

- S1 Portfolio Builder; S2 Portfolio Performance; S3 Portfolio Risk Analyzer; S4 Stock Correlation Analyzer; S5 Diversification Analyzer.
- Hypothetical, price-only, fractional-unit buy-and-hold analysis. No fees, taxes, dividend cash flows, rebalancing, currency conversion, or sector classifications.
- No real trades, user accounts, or account-based portfolio library. Accepted analysis inputs and results are stored privately for recovery, with completed and failed results expiring after 24 hours by default.
- Application prices must be real Alpha Vantage data. There is no synthetic or demo-data fallback; synthetic fixtures belong only in isolated tests.
- Use one supplied year and currency subset. Expose available dates and actual dates used; do not fill missing prices or misrepresent partial-year history as a full-year dataset.
- Preserve validated portfolio contracts, common-date rules, numerical definitions, and explained undefined results documented in `docs/api.md` and the implementation.
- Distinguish service registration from calculation health, and unknown discovery status from a confirmed service outage.
- The user confirmed that the documented product scope should be preserved, with no additional requirements introduced during initialization.

## Brand Commitments

The existing product name is Portfolio Lab. Existing refinement guidance in `docs/visual-refinement.md` asks future refinements to preserve the established application's identity and appeal. Initialization does not establish a replacement visual direction.

## Evidence on Hand

- `README.md`: product scope, real-data acquisition, local operation, services, and limitations.
- `docs/architecture.md`: service responsibilities, discovery and recovery mechanisms, and course alignment.
- `docs/api.md`: input, output, and portfolio contracts.
- `docs/recovery.md`: durable jobs, retention, and recovery semantics.
- `docs/verification.md`: requirement coverage and limits of the available verification.
- `docs/visual-refinement.md`: incumbent-interface decisions and recorded checks. Local screenshots referenced there live in ignored `test-results/` and are not guaranteed to travel with a checkout.
- `../implementation-readiness-and-plan.md`: earlier requirements analysis and planning context; prefer current implementation documentation where the plan has been superseded.

Do not invent testimonials, customers, investment outcomes, deployment status, or performance certification. Local verification does not establish cloud performance or full-year dataset compliance.

## Product Principles

1. Preserve analytical accuracy and make data provenance, date coverage, and limitations understandable.
2. Keep services independently usable and make discovery and failure behavior observable.
3. Help users complete and correct analysis inputs without losing their work.
4. Match claims to recorded evidence and preserve the educational simulation scope.

## Open Decisions

No additional product requirements or product-specific accessibility standard were established during initialization. Future scope changes require an explicit decision; missing information is not permission to invent capabilities or claims.
