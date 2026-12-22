---
name: "Bharat Stock Intelligence (AlphaQuant Pro)"
description: "Quiet-ledger dark institutional equity research and decision-support workstation for NSE/BSE markets."
colors:
  obsidian-ink: "#050508"
  ink-canvas: "#07080b"
  smoked-glass: "rgba(13, 15, 21, 0.72)"
  smoked-glass-raised: "rgba(10, 12, 17, 0.92)"
  hairline-border: "rgba(255, 255, 255, 0.08)"
  hairline-border-strong: "rgba(255, 255, 255, 0.12)"
  crisp-chalk: "#f8fafc"
  soft-chalk: "#e6e9f0"
  slate-frost: "#cbd5e1"
  slate-muted: "#94a3b8"
  slate-faint: "#64748b"
  signal-indigo: "#6366f1"
  signal-indigo-deep: "#4f46e5"
  signal-indigo-light: "#818cf8"
  signal-indigo-tint: "rgba(99, 102, 241, 0.15)"
  live-amber: "#fbbf24"
  live-amber-tint: "rgba(251, 191, 36, 0.12)"
  market-emerald: "#10b981"
  market-emerald-tint: "rgba(16, 185, 129, 0.12)"
  market-rose: "#f43f5e"
  market-rose-tint: "rgba(244, 63, 94, 0.12)"
  caution-amber: "#f59e0b"
  caution-amber-tint: "rgba(245, 158, 11, 0.12)"
  telemetry-cyan: "#06b6d4"
  telemetry-cyan-tint: "rgba(6, 182, 212, 0.08)"
typography:
  display:
    fontFamily: "Archivo, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "0.03em"
  headline:
    fontFamily: "Archivo, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "0.02em"
  title:
    fontFamily: "Archivo, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 600
    lineHeight: 1.35
    letterSpacing: "0.01em"
  body:
    fontFamily: "IBM Plex Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "0em"
  data:
    fontFamily: "IBM Plex Mono, ui-monospace, monospace"
    fontSize: "0.875rem"
    fontWeight: 600
    lineHeight: 1.35
    fontFeature: "'tnum' 1"
  mono:
    fontFamily: "JetBrains Mono, ui-monospace, SFMono-Regular, monospace"
    fontSize: "0.8125rem"
    fontWeight: 500
    lineHeight: 1.4
    fontFeature: "'tnum' 1"
  label:
    fontFamily: "Archivo, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.625rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "0.1em"
rounded:
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  full: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
components:
  card-default:
    backgroundColor: "{colors.smoked-glass}"
    textColor: "{colors.soft-chalk}"
    rounded: "{rounded.md}"
    padding: "16px"
  card-raised:
    backgroundColor: "{colors.smoked-glass-raised}"
    textColor: "{colors.crisp-chalk}"
    rounded: "{rounded.md}"
    padding: "16px"
  badge-elite:
    backgroundColor: "{colors.market-emerald-tint}"
    textColor: "{colors.market-emerald}"
    typography: "{typography.label}"
    rounded: "{rounded.full}"
    padding: "2px 8px"
  badge-high:
    backgroundColor: "{colors.telemetry-cyan-tint}"
    textColor: "{colors.telemetry-cyan}"
    typography: "{typography.label}"
    rounded: "{rounded.full}"
    padding: "2px 8px"
  badge-medium:
    backgroundColor: "{colors.caution-amber-tint}"
    textColor: "{colors.caution-amber}"
    typography: "{typography.label}"
    rounded: "{rounded.full}"
    padding: "2px 8px"
  badge-low:
    backgroundColor: "{colors.market-rose-tint}"
    textColor: "{colors.market-rose}"
    typography: "{typography.label}"
    rounded: "{rounded.full}"
    padding: "2px 8px"
  healthchip-fresh:
    backgroundColor: "{colors.market-emerald-tint}"
    textColor: "{colors.market-emerald}"
    typography: "{typography.label}"
    rounded: "{rounded.full}"
    padding: "2px 10px"
  skip-link:
    backgroundColor: "{colors.signal-indigo}"
    textColor: "{colors.crisp-chalk}"
    typography: "{typography.body}"
    rounded: "{rounded.sm}"
    padding: "8px 12px"
---

# Design System: Bharat Stock Intelligence

## Overview

**Creative North Star: "The Quiet Ledger"**

Bharat Stock Intelligence (`AlphaQuant Pro`) is a dark-only institutional equity research and decision-support workstation. Its aesthetic trades theatrical sci-fi HUD chrome for calm, high-density legibility: deep obsidian ink grounds, smoked-glass surfaces with restrained backdrop blur, crisp tabular numerals, and a disciplined two-tone structural accent system where color encodes market state and provenance rather than decoration.

The interface explicitly rejects sci-fi display letterforms (such as Rajdhani), ungrounded neon glows, fixed-attachment background washes that cause scroll repaint jank, and light/dark theme toggles that split shell chrome from dark-native analytical views. Every surface is built to keep prices, conviction tiers, and risk disclosures immediately scannable across both wide desktop workstations and mobile viewports.

**Key Characteristics:**
- Dark-only obsidian ink canvas (`#050508` to `#0b0d13` static vertical wash) with zero light-mode split.
- Smoked-glass cards (`14px`–`24px` backdrop blur) anchored by a `2px` semantic top-border accent.
- Two-tone structural accent: Signal Indigo (`#6366f1` / `#4f46e5`) for structure, brand, and focus rings; Live Amber (`#fbbf24`) for active navigation, live indicators, and primary CTAs.
- Quiet institutional typography pairing Archivo headings with IBM Plex Sans prose and tabular IBM Plex Mono / JetBrains Mono market data.

## Colors

A dark-only, high-contrast financial palette where neutrals provide calm depth and saturated hues are strictly reserved for directional market state, conviction tiers, and active focus.

### Primary
- **Signal Indigo** (`#6366f1` / `#4f46e5`, light `#818cf8`): Structural brand accent used for keyboard `:focus-visible` outlines, default card top-border accents, active-row washes, and scrollbar thumbs.
- **Live Amber** (`#fbbf24`): Active/live highlight accent used for active navigation labels and icons, primary call-to-action emphasis, and the second word of the wordmark.

### Secondary
- **Market Emerald** (`#10b981`, tint `rgba(16, 185, 129, 0.12)`): Bullish price movement, `S_ELITE` conviction badges, fresh data health chips, and bullish card top borders.
- **Market Rose** (`#f43f5e`, tint `rgba(244, 63, 94, 0.12)`): Bearish price movement, `C_LOW` / error states, high correlation heatmap cells, and bearish card top borders.
- **Caution Amber** (`#f59e0b`, tint `rgba(245, 158, 11, 0.12)`): Neutral/hold signals, `B_MEDIUM` conviction, and stale data warnings.
- **Telemetry Cyan** (`#06b6d4`, tint `rgba(6, 182, 212, 0.08)`): `A_HIGH` informational badges and secondary telemetry cues.

### Neutral
- **Obsidian Ink & Ink Canvas** (`#050508` / `#07080b`): Primary viewport ground rendered as a static vertical gradient (`#0b0d13` → `#08090d` → `#07080b`).
- **Smoked Glass & Raised Glass** (`rgba(13, 15, 21, 0.72)` / `rgba(10, 12, 17, 0.92)`): Card, panel, and control-bar surfaces.
- **Soft Chalk & Crisp Chalk** (`#e6e9f0` / `#f8fafc`): Default body text uses `#e6e9f0` to avoid harsh pure-white halation at small sizes; `#f8fafc` is reserved for primary headings and emphasis.
- **Tailwind Slate Neutrals** (`#cbd5e1` soft, `#94a3b8` muted, `#64748b` faint): Secondary labels, metadata, and captions. Never substitute indigo-tinted greys, which desynchronize against neutral slate controls.

### Named Rules
**The Semantic Color Discipline Rule.** Never spend Market Emerald, Market Rose, or Live Amber on decorative chrome; reserve them strictly for directional market state, conviction/health badges, and active UI state.

**The Neutral Slate Rule.** All secondary and muted text must use neutral Tailwind slate values (`#cbd5e1`, `#94a3b8`, `#64748b`) rather than hue-tinted greys so every shell and desk page reads as one unified surface.

## Typography

**Display / Body / Data-Mono Fonts:** Display & labels use `Archivo` (fallback `ui-sans-serif, system-ui, sans-serif`); body copy uses `IBM Plex Sans`; market prices and tabular figures use `IBM Plex Mono` (`--font-data`) and `JetBrains Mono` (`--font-mono`).

### Hierarchy
- **Display** (`700`, `1.5rem`, `1.2` line-height, `0.03em` tracking): Page titles and shell wordmarks, often uppercase in `.v6-title`.
- **Headline** (`700`, `1.125rem`, `1.3` line-height, `0.02em` tracking): Major dashboard section headers.
- **Title** (`600`, `0.9375rem`, `1.35` line-height, `0.01em` tracking): Card titles and empty-state headings.
- **Body** (`400`, `0.875rem`, `1.5` line-height, `0em` tracking): Analytical prose, disclosures, and control labels in `IBM Plex Sans`.
- **Data / Mono** (`500`–`600`, `0.8125rem`–`0.875rem`, `1.35`–`1.4` line-height, `tabular-nums`): Prices, percentages, timestamps, and terminal readouts so columns align vertically without jitter.
- **Label** (`600`, `0.625rem`, `1.2` line-height, `0.1em` tracking, uppercase): Card section labels (`.card-label`), conviction badges, and data-health chips.

## Layout

- **Page container (`.v1-page`):** Full-width fluid container (`w-full max-w-full`) with `16px` padding on mobile viewports and `24px` padding on `md` (`768px`+) screens, separating major sections by `24px` (`space-y-6`).
- **Section & header rhythm (`.v1-section`, `.v1-header`):** `16px` vertical rhythm (`space-y-4`) between section blocks; headers use a wrapping flex row (`gap: 16px`) with a shrinking title column (`flex-1 min-w-0`) and action cluster (`gap: 8px`).
- **Responsive targets:** Equal priority across desktop workstations and mobile web (`640px` `sm`, `768px` `md`, `1024px` `lg`, `1280px` `xl` Tailwind breakpoints).

## Elevation & Depth

Depth is achieved through layered smoked-glass translucency (`backdrop-filter: blur(14px) saturate(140%)` for standard cards, `blur(24px) saturate(160%)` for raised overlays) paired with deep ambient drop shadows and a `1px` inner top highlight (`inset 0 1px 0 rgba(255, 255, 255, 0.04)`).

**Shadow Vocabulary:**
- **Standard card shadow (`--bsi-shadow-sm`):** `0 1px 2px rgba(0, 0, 0, 0.35), 0 8px 24px -12px rgba(0, 0, 0, 0.5)` — resting elevation for `.v1-card` and `.v6-card`.
- **Interactive hover lift (`--bsi-shadow-md`):** `0 2px 4px rgba(0, 0, 0, 0.35), 0 12px 32px -12px rgba(0, 0, 0, 0.55)` paired with `translateY(-2px)` on clickable cards.
- **Raised / modal overlay (`--bsi-shadow-lg`):** `0 4px 20px rgba(0, 0, 0, 0.4), 0 24px 56px -16px rgba(0, 0, 0, 0.6)` — used for `.glass-strong` popovers and dialogs.
- **Semantic ambient glows (`glow-accent`, `glow-up`, `glow-down`):** `1px` tinted ring (`0.18` alpha) plus a soft `20px`–`24px` ambient spread (`0.06`–`0.07` alpha) used sparingly for highlighted signal cards.

**The Static Canvas Rule.** Never apply `background-attachment: fixed` to viewport backgrounds; use a static linear gradient so scrolling composites without full-viewport repaints.

## Shapes

- **Cards and panels:** Consistently rounded `12px` corners (`--bsi-radius-md`) framed by a `1px solid rgba(255, 255, 255, 0.08)` border and a `2px` colored top border.
- **Controls and inputs:** `8px` corners (`--bsi-radius-sm`) for buttons, inputs, and skip links.
- **Pills, badges, and chips:** Full capsule radius (`9999px`) for `.v1-badge`, `.bsi-badge`, and `.bsi-healthchip`.
- **Modals and large shells:** `16px`–`20px` corners (`--bsi-radius-lg`, `--bsi-radius-xl`).

## Components

- **Smoked-Glass Card (`.v1-card`, `.v6-card`):** Translucent dark ledger container (`rgba(13, 15, 21, 0.72)`, `14px` blur, `12px` radius, `16px` padding) with a `2px` top-edge semantic signal (`indigo` default, `emerald` `.v1-card-up`, `rose` `.v1-card-down`, `amber` `.v1-card-neutral`). Interactive cards (`<a>`, `<button>`, `.cursor-pointer`) lift `-2px` on `:hover`; entrance animation (`v1-card-in`, `0.35s ease-out`) is disabled under `prefers-reduced-motion: reduce`.
- **Conviction Badge (`.v1-badge`, `.bsi-badge`):** Compact uppercase pill (`2px 8px` padding, `9999px` radius, `10px`–`12px` bold) encoding tier (`S_ELITE` emerald, `A_HIGH` sky/cyan, `B_MEDIUM` amber, `C_LOW` rose/slate) with `1px` tinted border.
- **Data Health Chip (`.bsi-healthchip`):** Uppercase `Archivo` pill (`2px 10px` padding, `10px` font, `9999px` radius) signaling feed freshness (`fresh` emerald, `stale` amber, `error` rose).
- **Keyboard Focus & Skip Link (`:focus-visible`, `.skip-link`):** Global `2px solid #6366f1` outline with `2px` offset (`2px` radius) on keyboard navigation only (never shifting layout); `.skip-link` surfaces at top-left on focus with `#6366f1` fill and `#ffffff` text.
- **Custom Scrollbar:** `5px` thin trackless scrollbar with `rgba(99, 102, 241, 0.2)` thumb (`0.4` on hover), `4px` radius.

## Do's and Don'ts

### Do:
- **Do** pair every numeric price, percentage, return, and timestamp with `tabular-nums` (`IBM Plex Mono` or `JetBrains Mono`) so columns align cleanly.
- **Do** use `.v1-card` (or `.v1-card-up` / `.v1-card-down` / `.v1-card-neutral`) with raw CSS glass properties rather than composing `@apply glass` inside `@layer utilities`.
- **Do** keep `2px solid #6366f1` `:focus-visible` outlines unobstructed on all interactive buttons, links, and table rows.
- **Do** test every dashboard card and data table at both desktop (`1280px+`) and mobile (`375px`–`640px`) viewports.

### Don't:
- **Don't** introduce a light mode toggle or light-background shell chrome; the application is dark-only (`#050508`–`#0b0d13`).
- **Don't** reintroduce `Rajdhani`, `Space Mono`, or `background-attachment: fixed` radial washes.
- **Don't** replace neutral Tailwind slate muted text (`#94a3b8`, `#64748b`) with indigo-tinted greys.
- **Don't** remove or soften `AlphaHonesty` / "Unproven ranking" disclosures to make unvalidated signals look like guaranteed alpha.
