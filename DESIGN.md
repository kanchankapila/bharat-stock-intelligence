---
name: "Bharat Stock Intelligence"
description: "The Clear look: light, roomy stock research pages where a plain-language finding sits beside each chart."
colors:
  page: "#eef2f4"
  panel: "#ffffff"
  well: "#f4f7f8"
  border: "#e0e7eb"
  border-strong: "#c9d4da"
  ink: "#13212b"
  text-secondary: "#2f414d"
  text-muted: "#56656f"
  petrol: "#0b5c73"
  petrol-soft: "#dfe9ed"
  up: "#15794c"
  up-soft: "#e6f3ec"
  down: "#bd3529"
  down-soft: "#fbeae8"
  caution: "#8f5a0c"
  caution-soft: "#fbf1df"
typography:
  display:
    fontFamily: "Schibsted Grotesk, ui-sans-serif, system-ui, sans-serif"
    fontWeight: 700
  body:
    fontFamily: "Schibsted Grotesk, ui-sans-serif, system-ui, sans-serif"
    fontWeight: 400
rounded:
  sm: "8px"
  md: "10px"
  full: "9999px"
---

# Design System: Bharat Stock Intelligence

Chosen by the owner on 2026-12-24 from three previews ("A. Clear"). It replaced the dark "Quiet Ledger" look.

## Idea

One investor opens this in daylight to decide what to buy, sell or avoid. Each page answers its question first in a sentence, then shows
the chart or table behind it, then the detail. Light surfaces, one accent colour, and colour used only to say something.

## Colour

Tokens live in `src/index.css`: `:root` holds the palette, `@theme` maps Tailwind's ramps onto it.

- **The slate ramp is inverted.** `text-slate-200` is dark text, `bg-slate-900` is a pale well, `border-slate-800` is a light hairline.
  This is what lets components written for the old dark look render correctly. `text-ink` is the strongest text and `bg-white` a panel.
- **Petrol** (`indigo`, `blue`, `sky`, `cyan` all map to it) marks what can be pressed, what is selected and the main chart line.
- **Green and red** mean up and down, or for and against. **Amber** means caution or stale. Never use them as decoration.
- Colour never carries a meaning alone: pair it with a sign, an arrow or a word.
- Text needs 4.5:1 against what it sits on. On filled map tiles use `tileColour()` from `src/components/charts/market.tsx`, which keeps white readable.

## Type

Schibsted Grotesk throughout, with tabular figures for numbers. Page title, section title, card title and body are the `v1-title-page`,
`v1-title-section` and `v1-title-card` classes and 14 to 15 px text. Sentence case everywhere: no all-caps labels and no small label
above a title. Exchange symbols and vendor ratings keep their capitals.

## Layout

- `V1PageFrame` draws the page header (title, one sentence on what the page is for, actions) and the page margin. A page that draws its own
  header uses the `v1-page` class for the same margin. Never stack two titles.
- `v1-card` is the one panel: white, 10 px corners, no border and no shadow on the pale page. Do not put a card in a card. Inside a panel,
  separate with space, a hairline, or a pale well.
- Shadows belong only to things that float: menus, dialogs, tooltips, toasts.
- Every page must fit a 390 px phone without sideways scrolling. A wide table scrolls inside its own panel.

## Menu

`AppShell.tsx`: six items at the top (`PRIMARY_NAV`), the neighbouring pages in the row below, and "All pages" with every page.
`NAV_GROUPS` stays the one complete page list; `sidebarRoutes.test.ts` fails if a route is missing from it. Phones get a bottom bar.

## Charts

Use the parts in `src/components/charts/` (`kit.tsx`, `market.tsx`, `stock.tsx`) before writing a new chart.

- Label lines and levels directly. Use a legend only for two or more series that cannot be labelled.
- One vertical scale per chart. Recessive grid, thin marks, a tooltip on hover.
- Keep loading, failed and empty apart (`PanelState`). A missing value is a dash, never a zero, and never a bar at a made-up width.

## Findings

Sentences that read like an analyst's come from `src/lib/findings.ts`, which turns stored numbers into text by fixed rules. A finding
states a number that is on the page, drops out when its data is missing, and never forecasts. Add a rule and its test there; do not write
market commentary inside a component.

## Honesty

- A score is a rank, never a probability.
- The "no verified edge", "low data", "unproven ranking" and source or date lines stay, in plain view.
- Show a plan with its holding period, its odds and its evidence.

## Avoid

Gradients, glow, glass, side stripes, emojis as icons, numbered or slogan headings, a dark mode toggle, and any second navigation.
