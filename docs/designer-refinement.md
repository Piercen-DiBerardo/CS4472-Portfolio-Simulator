# Garden Studio frontend refinement

This pass refines the existing Portfolio Lab consumer rather than replacing its identity. The brief explicitly preserves its palette, personality, visual richness, illustration, and analytical functionality. Source decisions were grounded in `DESIGN.md`, the saved frontend critique, the current interface, and matched desktop/mobile captures.

## Highest-impact decisions

- Keep the complete editorial welcome composition on Overview. Service routes lead with their workspace rather than repeating the welcome above every task. Selection focuses the workspace, and mobile retains an explicit Overview return link.
- Remove repeated uppercase pre-heading labels; let headings and supporting descriptions establish the hierarchy. Preserve the Georgia/Arial pairing and existing wordmark instead of introducing a new font or visual direction.
- Keep the sage-and-apricot hero and floating portfolio illustration. Retain all five service accents, SVG line icons, gentle corners, and the colored toolkit surfaces.
- Remove unnecessary panel framing, the form's central divider, repeated interior rules, and separate boxes around every result metric. An emphasized result remains on a sage surface; supporting values sit directly on the page. Table rules remain where they help reading.
- Place the complete system-availability section after the working content. Preserve its five services, instance counts, registry states, refresh, endpoints, and recovery details. Its structure now uses spacing and a light alternating row tone rather than enclosing everything in nested borders.
- Increase contrast and selected operational text sizes. Add consistent SVG action marks in place of remaining character-based controls. Mobile inputs retain 16px text and primary actions have a larger full-width target.

## Interaction details

Service selection and successful completion now direct focus to the selected workspace or results. Errors focus their summary, use readable field names, and associate affected controls with the explanation. Server validation remains authoritative: this pass does not change accepted inputs, request payloads, financial formulas, or job recovery.

Selected stocks' overlapping date bounds appear beside date controls, with a reminder that missing dates are excluded. These bounds do not claim an uninterrupted trading calendar or full-year coverage. Existing actual result dates and observation counts remain.

Search now includes the human-readable labels actually displayed in the toolkit alongside registry metadata and server search matches. This addresses a discrepancy encountered in live testing: the local registry published the name `JOB_RETENTION`, so its response alone did not recognize the displayed phrase “Risk analysis.” Registry publication itself was not changed.

## Verification

- Production build and TypeScript validation completed successfully.
- All 11 existing frontend regression tests passed, including real HTTP registry failover and timeout behavior. The networking-dependent tests were run with local networking enabled after the restricted attempt could not bind a port.
- Live browser checks covered all five services: builder, performance, risk, correlation, and diversification; portfolio handoff; chart-data disclosure; invalid allocation feedback and associations; stock add/remove; service search; JSON export; Overview return; and the keyboard skip link.
- Overview and service/result layouts were checked at 320, 390, 768, and 1280px. No horizontal page overflow was observed.
- The unchanged AAPL/AMZN, 60/40, USD 10,000, June 18–November 9, 2026 case produced final value **$11,429.55**, gain **$1,429.55**, and return **14.30%**, over 100 common price dates, matching the previous recorded result.
- Risk displayed daily volatility **1.39%**, annualized volatility **22.03%**, and maximum drawdown **7.45%**. Correlation displayed **−0.1095** between the two stocks. Diversification displayed concentration **0.520**, effective holdings **1.923**, and largest allocation **60.00%**.
- A source comparison against the saved baseline confirmed HTTP handling, chart calculations, durable analysis requests, submission payload construction, portfolio handoff, and JSON export logic were unchanged.
- Browser-observed text/background pairs measured 5.01:1 for the intro, 5.22:1 for hero supporting text, 6.22:1 for toolkit descriptions, 5.30:1 for inactive service navigation and workspace descriptions, and 5.01:1 for service identifiers. This was targeted verification, not a complete accessibility certification.
- Temporary app processes were stopped and the browser viewport override was reset.

## Review artifacts

Before/after screenshots and source copies are under the ignored `test-results/designer-refinement/` directory. They are local review artifacts rather than application assets. Representative images include `before-desktop.png`, `before-mobile.png`, `after-desktop.png`, `after-mobile.png`, `after-performance-desktop.png`, `after-error-mobile.png`, and `overview-320.png` through `overview-1280.png`.

No backend, analytical domain, API contract, persistence, dependency, or deployment configuration was changed. The design record remains the starting authority; this pass does not silently regenerate its companion data or invent a new visual system.
