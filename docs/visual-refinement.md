# Portfolio Lab visual refinement

The brief was to preserve the existing attractive application and refine the details that feel generic. These are art-direction judgments about the interface, not a claim that a visual feature can prove how a website was made.

The audit was completed before source edits. Baseline screenshots and the original two edited source files were saved under `test-results/visual-refinement/`. The original sage-and-peach palette, serif display typography, overall composition, rounded cards, floating illustration, soft shadow, and hover motion remain.

## Phase 1 audit

| Indicator | Why it contributes to a generic appearance | Specific refinement | How the current appeal is preserved | Impact |
| --- | --- | --- | --- | --- |
| Mixed Unicode icons | Different glyph proportions and stroke weights look like placeholders rather than a deliberate product family. | Replace service, navigation, search and action glyphs with consistent small SVG line icons. Preserve the striped square wordmark motif. | Retain existing icon tiles, accent colours and placement. | Medium |
| Repeated slogan-style supporting captions | Similar promotional rhythms repeat in the page introduction, hero, illustration and toolkit, making the copy feel assembled from interchangeable sections. | Keep both main headlines; use portfolio-specific supporting labels and clear descriptions of what each service measures. | Preserve the editorial type hierarchy, tone and whitespace. | Low |
| One arrow style for different meanings | A noninteractive badge, internal actions, and external links all suggest the same destination behavior. | Keep arrows on actions; use straight arrows for internal movement and diagonal arrows for the standalone external service link. Remove the decorative arrow from the noninteractive capsule. | Retain the capsule, icon treatment, and hero call to action. | Low |
| Uniform metric-card emphasis | Identical visual weight gives no indication of the main result within a view. | Emphasize initial capital in the builder, final value in performance, maximum drawdown in risk, and effective holdings in diversification. | Keep the existing three-card arrangements and serif figures; add only a slightly deeper sage surface and fine border to the relevant metric. | Medium |
| Tiny, pale working text and undifferentiated numbers | Labels, source context and important numerical information recede almost as much as decorative annotations. | Increase selected operational text sizes and contrast; use tabular-number styling; align numeric table columns. Use 16px mobile form text. | Keep the original font families, muted green colour family, generous spacing, and compact annotation style. | Medium |
| Card accents tied to position | Search filtering can change a service's colour because its accent was assigned by nth-child position. | Assign the existing accents to service identities instead. | Retain all original pastel colours. | Low |
| Mobile illustration crop and last-card proportions | Text in the illustration is cropped, while an unconditional last-card span makes a four-service layout look unbalanced. | Evaluate a smaller illustration; make the last card span two columns only when it is the unmatched odd item. | Retain the hero artwork, circles, paper card and responsive card grid. The experimental illustration resize was rejected after comparison. | Medium |

## Phase 2 changes retained

Source changes are confined to `frontend/components/PortfolioLab.tsx`, `frontend/components/InterfaceIcon.tsx`, and `frontend/app/globals.css`. Next.js also generated its framework guidance file `frontend/AGENTS.md` when the development server started.

- Consistent SVG icon strokes and optically matched dimensions.
- Concrete service descriptions and quieter supporting copy; original main headlines retained.
- Stable service-specific accent colours, including filtered results.
- Subtle emphasis assigned to the appropriate result metric rather than always the first tile.
- More readable form labels, source annotations and chart labels within the existing palette.
- Tabular-number styling and numeric table alignment; correlation matrix cells remain centred.
- Mobile card balancing when services are unavailable; input text remains readable without horizontal page overflow at the tested narrow widths.
- Accessible pressed states for service-navigation controls and decorative SVGs hidden from assistive technology. Existing focus rings, labels, chart alternatives and reduced-motion rules remain.

No calculation, endpoint, data contract, request handling, portfolio state transformation, registry behavior or backend source was changed in this pass.

## Phase 3 comparison and reversions

Desktop comparisons use matched 1280 × 720 viewports. Mobile comparisons use a 390px viewport. Full-page performance screenshots use the same AAPL/AMZN portfolio, weights, capital, dates and real-data snapshot.

Two experiments were corrected or reverted:

1. Replacing font glyphs with SVGs initially compressed the desktop navigation rows. Their original vertical rhythm was restored with an explicit minimum height.
2. A smaller, more contained mobile paper illustration competed with the descriptive copy. That resize was reverted. The original hero proportions, cropped artwork and soft decorative circles remain.

The final comparison retains the original visual richness. The main changes are in the smaller component details and the financial working area, not a new layout or a simplified theme.

## Screenshots

| View | Before | After |
| --- | --- | --- |
| Desktop overview | [Original](../test-results/visual-refinement/original-desktop.jpg) | [Refined](../test-results/visual-refinement/revised-desktop.jpg) |
| Full overview | [Original](../test-results/visual-refinement/original-overview.jpg) | [Refined](../test-results/visual-refinement/revised-overview.jpg) |
| Performance results | [Original](../test-results/visual-refinement/original-performance.jpg) | [Refined](../test-results/visual-refinement/revised-performance.jpg) |
| Mobile performance form | [Original](../test-results/visual-refinement/original-mobile.jpg) | [Refined](../test-results/visual-refinement/revised-mobile.jpg) |

Screenshots are review artifacts in the ignored test-results directory. They are not included in a default Git commit. The development-tool badge visible in the captures is not part of the production application.

## Verification

- TypeScript checking and Next.js production build passed.
- All five existing discovery/failover tests passed.
- Live browser checks covered S1 building and portfolio handoff, S2 performance, S3 risk, S4 correlation, invalid-allocation feedback, chart-table expansion, and JSON download.
- The baseline and revised performance result both show final value **$11,429.55**, gain **$1,429.55**, and return **14.30%**, over 100 common dates for the unchanged test inputs and snapshot.
- Search for risk preserves S3's lavender accent when S3 is the only result.
- Responsive screenshots were checked at 320, 390, 768 and 1280 pixels; no horizontal page overflow was observed at the two additional narrow/tablet checks.
- S5 was already unregistered when the audit began. Its runtime state was left untouched, so a live S5 browser check was not performed. Its calculation and request code remain unchanged.

This was targeted visual verification, not a full accessibility certification or a new cloud/performance validation.
