---
name: Portfolio Lab
description: The Garden Studio — calm editorial framing and precise analytical controls.
colors:
  botanical-green: "#315d44"
  ink: "#253a2e"
  muted: "#7b837a"
  working-text: "#68775e"
  chalk-paper: "#f8f9f5"
  white: "#ffffff"
  line: "#e4e8df"
  apricot: "#e8bb95"
  hero-sage: "#e9eedf"
  field-paper: "#fcfdf9"
  metric-paper: "#f6f8f1"
  metric-emphasis: "#eef3e7"
  metric-border: "#dce6d3"
  focus-apricot: "#c78350"
  service-sage: "#f1f4e9"
  service-sage-ink: "#658051"
  service-apricot: "#f8ede3"
  service-apricot-ink: "#bf895b"
  service-lavender: "#ecedf7"
  service-lavender-ink: "#8686b4"
  service-teal: "#e7f1ee"
  service-teal-ink: "#668b83"
  service-gold: "#f7f1dd"
  service-gold-ink: "#b29a56"
  error-paper: "#fff0e9"
  error-ink: "#974e35"
typography:
  display:
    fontFamily: "Georgia, serif"
    fontSize: "48px"
    fontWeight: 400
    lineHeight: 1.15
    letterSpacing: "-1.8px"
  hero:
    fontFamily: "Georgia, serif"
    fontSize: "36px"
    fontWeight: 400
    lineHeight: 1.14
    letterSpacing: "-1px"
  headline:
    fontFamily: "Georgia, serif"
    fontSize: "27px"
    fontWeight: 400
    lineHeight: 1.2
    letterSpacing: "-0.6px"
  title:
    fontFamily: "Arial, Helvetica, sans-serif"
    fontSize: "13px"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-0.08px"
  body:
    fontFamily: "Arial, Helvetica, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "Arial, Helvetica, sans-serif"
    fontSize: "11px"
    fontWeight: 400
    lineHeight: 1.6
  metric:
    fontFamily: "Georgia, serif"
    fontSize: "27px"
    fontWeight: 400
    lineHeight: "normal"
    letterSpacing: "-0.65px"
rounded:
  control: "5px"
  metric: "6px"
  navigation: "7px"
  card: "8px"
  panel: "9px"
  illustration: "10px"
  hero: "11px"
  system-panel: "12px"
spacing:
  xs: "7px"
  sm: "10px"
  md: "12px"
  lg: "20px"
  xl: "24px"
  panel-inline: "30px"
  desktop-gutter: "48px"
components:
  button-primary:
    backgroundColor: "{colors.botanical-green}"
    textColor: "{colors.white}"
    rounded: "{rounded.control}"
    padding: "12px 22px"
  button-text:
    backgroundColor: "transparent"
    textColor: "#68825c"
  input-field:
    backgroundColor: "{colors.field-paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "11px 13px"
  service-card:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.card}"
    padding: "17px 15px"
  workspace-panel:
    backgroundColor: "{colors.white}"
    rounded: "{rounded.panel}"
    padding: "29px 30px"
  metric:
    backgroundColor: "{colors.metric-paper}"
    rounded: "{rounded.metric}"
    padding: "17px"
  metric-emphasized:
    backgroundColor: "{colors.metric-emphasis}"
    rounded: "{rounded.metric}"
    padding: "17px"
---

# Design System: Portfolio Lab

## Overview

**Creative North Star: "The Garden Studio"**

The Garden Studio is soft, organic, and welcoming. Botanical color, Chalk Paper surfaces, and editorial serif headings make historical portfolio analysis approachable. Keep the analytical controls precise and the supporting language calm.

Depth is layered and quiet: white and pale-sage surfaces, fine borders, and restrained ambient shadows. Components are softly shaped and precise, combining welcoming edges with clear analytical controls. This records the existing consumer interface rather than proposing a new visual direction.

**Key Characteristics:**
- Botanical greens, paper-like neutrals, and restrained Apricot accents.
- Editorial headings paired with practical sans-serif controls.
- Quiet layers, gentle corners, and ambient illustration depth.
- Stable service accents and deliberate numerical emphasis.

## Colors

The palette pairs Botanical Green with Chalk Paper and warm Apricot, supported by pale service-specific accents. Frontmatter values are the normative extracted tokens; descriptive names were confirmed by the user.

### Primary

- **Botanical Green:** primary actions, chart strokes, brand mark, and discovery links.
- **Ink:** primary content and headings; **Working Text** gives operational labels a stronger reading weight than decorative muted text.

### Secondary

- **Apricot:** the existing warm accent token. The hero orb uses a nearby literal shade; preserve that distinction rather than silently replacing it.
- **Service Sage / Apricot / Lavender / Teal / Gold:** icon-tile pairs for S1 through S5, respectively. These are service accents, not a universal semantic success/warning scale.

### Neutral

- **Chalk Paper:** application canvas. **White:** navigation and working panels.
- **Line:** subtle panel borders and table separators.
- **Hero Sage:** broad introductory surface. **Field Paper:** form controls. **Metric Paper:** result tiles; **Metric Emphasis** and its border identify the principal result.
- **Muted:** secondary inherited text. It is an observed color, not a blanket recommendation for small working labels.

### States

Focus uses a warm Apricot outline. Errors use Error Paper with Error Ink. Availability distinguishes green registration, brown warning, and gray unknown states; labels carry their meaning independently of hue.

**The Service Identity Rule.** Assign toolkit accents by service identity, so filtering never changes a service’s color.

## Typography

**Display Font:** Georgia with serif fallback, as shipped.
**Body Font:** Arial, Helvetica, sans-serif.

The serif creates the editorial character; the sans-serif supports compact labels, navigation, tables, and controls. The frontmatter records the implementation rather than introducing new fonts or a mathematically regular type scale.

### Hierarchy

- **Display:** page headings; steps down to (40px) at the tablet breakpoint and (36px) on mobile.
- **Hero:** introductory heading; mobile uses (30px).
- **Headline:** workspace/results headings. Toolkit and system headings use nearby contextual sizes (25px desktop, 22px mobile).
- **Title:** analytical form section headings. Service-card titles use (12px), rising to (14px) on large screens.
- **Body:** inherited base typography; much of the compact interface explicitly uses (10–13px).
- **Label:** operational labels. Mobile stock, allocation, and settings inputs use (16px).
- **Metric:** serif financial figures. The emphasized metric uses (30px), reduced to (28px) on mobile; ordinary mobile metrics use (25px).

**The Numerical Alignment Rule.** Use tabular numerals in financial inputs and results; align numeric table columns right except in the centered correlation matrix.

## Layout

The desktop consumer has a fixed left navigation rail (237px), a top bar (73px), and a main content area with (48px) horizontal gutters and a maximum width of (1430px). The main top inset is (43px), increasing to (50px) on very large screens. An introductory composition sits above the toolkit, availability panel, and analysis workspace; this is incumbent page composition, not a required sequence for every future surface.

The toolkit starts with five equal columns and (13px) gaps. At viewport widths of (1150px) or below, the rail becomes (200px), gutters become (28px), and toolkit columns reduce to three. The two-column form uses a (1.08fr / 1fr) split, a fine divider, and a (45px) gap, reducing to (25px) at the tablet breakpoint.

At (780px) or below, navigation becomes a top strip with horizontally scrollable service controls. Main gutters become (20px), toolkit cards form two columns with (10px) gaps, and forms and metrics stack. Only an unmatched odd final toolkit card spans both columns. The availability list moves instance counts onto a secondary line. At (1500px) and above, toolkit cards gain height and slightly larger titles.

Spacing entries in the frontmatter are observed repeated measurements, not CSS variables or a universal spacing scale. Keep local component proportions when extending them. Tables scroll within their container; the chart table is capped at (380px) height. Source identifiers and endpoint links wrap rather than widening the page.

## Elevation & Depth

Use tonal layers and fine borders for ordinary working surfaces. The quiet depth description is user-confirmed. The floating, slightly rotated illustration is the principal ambient elevation cue; cards primarily signal interaction through border changes and a small lift.

### Shadow Vocabulary

- **Floating illustration:** `0 15px 40px #57674112`, paired with the existing card rotation (−6deg).
- **Chosen toolkit card:** `0 0 0 1px #7b986822, 0 3px 12px #315d4406`; a restrained selection ring and ambient lift.

**The Quiet Depth Rule.** Separate working panels with tone and fine borders; reserve pronounced ambient depth for the floating illustration.

## Shapes

Controls use compact, gently curved corners. Toolkit cards, working panels, the hero, and the system panel use progressively broader corners as recorded in the frontmatter. Fine borders keep edges legible against the Chalk Paper canvas. Circular availability dots and the hero’s overlapping orbs provide softer shapes without changing the rectilinear form structure. The project capsule uses a pill-like (20px) radius.

## Components

### Buttons

Softly shaped and precise. Primary analysis actions use Botanical Green, white text, compact corners, and a minimum height (44px). Their final type size is (12px). The hero action is a separate, smaller variant with (12px 17px) padding and (10px) text. Text actions are transparent, green, and typically (11px).

Focus-visible uses a warm outline (3px) with a (3px) offset on buttons, links, inputs, selects, and disclosure summaries. Disabled buttons retain their styling with opacity (.55) and an unavailable cursor; the availability refresh control has its own waiting state. There is no dedicated primary-button hover color in the current source: do not invent one as an extracted token.

### Cards / Containers

Toolkit cards use white, fine borders, compact padding, and a minimum height (167px), increasing to (185px) on wide screens and reducing to (150px) on mobile. Hover moves them up (3px) and adjusts the border over (.15s). Selected cards use the chosen-card shadow vocabulary. Icon tiles keep service-specific color identity.

Workspace and result panels share white fill, a fine border, broad corners, and generous padding; mobile padding is (23px 20px). The system-availability panel is a related, distinct container with its own (12px) corners and (24px 26px) padding, reduced to (20px 16px) on mobile.

### Inputs / Fields

Pale field surfaces, thin borders, and compact corners keep inputs quiet but distinct. Stock selectors and allocation inputs form aligned rows with a small remove control. Desktop weight fields are (100px) wide; mobile uses (82px). Settings inputs use the field primitive in the frontmatter. Mobile input typography increases to prevent tiny working text.

Errors appear in an explicit warm error panel with field details; incomplete allocation totals use a warning treatment. Preserve entered values and visible error explanations. The search input sits inside a white bordered search container with an SVG magnifier.

### Navigation

Desktop navigation has softly rounded rows, a pale hover/overview treatment, and a sage selected treatment with stronger green text. Service controls keep SVG icons and an optional availability dot. Desktop rows have a minimum height (54px). Mobile uses compact horizontal controls with no service dots; preserve accessible pressed-state semantics.

### Status Capsule and Availability Rows

The project capsule is a fine-bordered, noninteractive identity label, hidden on mobile. Availability states pair small circular markers with explicit labels. The availability panel uses aligned service IDs, names, states, and instance counts, followed by a disclosure for endpoints and recovery policy. Do not style an unchecked backup as a confirmed outage.

### Metric Tiles, Charts, and Tables

Result tiles place a small sans-serif label above a serif value. Emphasis follows the analysis: initial capital in the builder, final value in performance, maximum drawdown in risk, and effective holdings in diversification. Values use tabular figures.

Line charts combine Botanical Green strokes with a pale filled area and dashed grid lines. Preserve accessible chart names and the expandable data table. Numeric result columns align right; correlation cells remain centered, with signed green/warm fills and a labeled neutral treatment for undefined values. Allocation bars cycle through the existing five-color chart series; chart series colors are separate from toolkit service identity.

### Motion and Icons

Toolkit hover transitions use (.15s); motion is disabled under `prefers-reduced-motion: reduce`, which also disables smooth scrolling. Preserve this behavior when extending the system. The interface uses a consistent inline SVG line-icon family; brand and navigation sizes are optically adjusted in the stylesheet. Keep chart shapes and the illustrative portfolio paper distinct from action icons.

## Do's and Don'ts

### Do:
- **Do** preserve the established palette, editorial hierarchy, rounded surfaces, and SVG line-icon family.
- **Do** retain clear focus indicators, mobile form readability, reduced-motion behavior, and chart data alternatives.
- **Do** emphasize the meaningful metric for each analysis rather than the first metric by position.
- **Do** distinguish unknown, warning, and registered states with text as well as color.

### Don't:
- **Don’t** reassign service colors when search results reorder or filter.
- **Don’t** replace analytical labels with decorative symbols or use color alone to explain a result.
- **Don’t** turn the floating illustration’s rotation or shadow into the default treatment for working panels.
- **Don’t** treat observed tiny annotations or muted text as a required readability standard for new screens.


This record describes the Next.js consumer in `frontend/app/globals.css`, `frontend/components/PortfolioLab.tsx`, `frontend/components/InterfaceIcon.tsx`, and `frontend/components/SystemAvailability.tsx`, corroborated by the saved overview and availability screenshots. The older overview capture predates the availability panel; current source and its dedicated capture resolve that difference. The app was not running during extraction, so computed browser styles were not sampled. The standalone JSON service pages have a separate minimal stylesheet; their defaults are not promoted into the consumer’s system.
