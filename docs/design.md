# Pulso — design system and screen specs

Visual system for the local web dashboard (`127.0.0.1`, React + TypeScript + Vite + uPlot).
Tokens live in `web/src/styles/tokens.css`; this document is the contract for components and screens.
Pulso is not affiliated with WHOOP and shares no assets, names or colour identity with it.

## 1. Principles

1. **Calm first, data on demand.** One headline number per card, detail one interaction away.
2. **Honest numbers.** Every metric shows its quality state. Estimates say "estimate". Insufficient data is
   shown as such, never as zero or a filler value. Nothing is a diagnosis.
3. **Explainable.** Every metric has a "Why this number" affordance that cites the method (docs/science.md).
4. **Colour is never the only signal.** Bands also carry a label and a shape (ring arc length, icon).
5. **Local and quiet.** No external fonts, images, scripts or network calls. System font stack only.
6. **Dense but legible.** Dashboard density on desktop (4-column grid), single column on mobile.

## 2. Identity

- Name treatment: lowercase **pulso** in the sans stack, weight 680, tracking −0.01em, beside the mark
  of `packaging/pulso.svg` (a pulse trace on a transparent background). The header uses this asset
  as a mask in the active theme’s accent colour, at 32 px in the sidebar and the mobile top bar.
  The favicon (`web/public/favicon.svg`) carries the same artwork with light/dark teal colours.
- Visual character: warm and calm. Ink-blue dark surfaces, soft card shadows, rounded cards, a domain
  colour per subject and large tabular numerals. On Omarchy the accent and the corner rounding follow the
  desktop (a desktop with rounding 0 gives square cards).

### 2.1 Icons

One set, Lucide (`lucide-react`, ISC), only through `components/Icon.tsx`, which names icons by meaning.
Icons are decorative (`aria-hidden`); adjacent text carries the meaning. Every navigation item, card
header, stat tile, disclosure, status chip and empty state has one. `lib/domain.ts` maps a metric id to
its icon and domain, so metric cards, tiles, trend cards and the Science list agree without per-screen
choices. `components/IconChip.tsx` draws an icon on a soft tile in the domain colour.

### 2.2 Illustrations

`components/Illustration.tsx`: hand-written inline SVG line art (strap, night, chart, search, offline,
journal, alarm, calm) on a soft blob in the domain colour. `EmptyState` uses them large for a whole
screen; `EmptyNote` small beside the reason inside a card. No external assets.

## 3. Colour

Dark is default; light follows `prefers-color-scheme` and `<html data-theme="light|dark">` overrides it.
All values are tokens in `tokens.css`; components must not hard-code colours.

| Role | Dark | Light |
|---|---|---|
| `--bg` | #0B0F14 | #F5F7FA |
| `--surface-1` (cards) | #121820 | #FFFFFF |
| `--surface-2` (raised, inputs) | #1A222C | #EEF2F6 |
| `--border` | #263140 | #D5DCE5 |
| `--text` | #E8EDF3 | #101820 |
| `--text-muted` | #9AA7B6 | #4A5766 |
| `--text-faint` (captions, axes) | #8190A2 | #5A6676 |
| `--accent` | #5CC8D7 | #0B6E7F |

### 3.1 Recovery bands (0–100)

| Band | Range | Label | Dark fill / text | Light fill / text |
|---|---|---|---|---|
| Low | 0–33 | "Low" | #FF7A8A / #FF7A8A | #D6334C / #B3243B |
| Moderate | 34–66 | "Moderate" | #F5B84A / #F5B84A | #C07F00 / #7A5000 |
| High | 67–100 | "High" | #4FD1A1 / #4FD1A1 | #0F8F65 / #0B6B4B |
| Not available | — | "Calibrating" / "No data" | #6B7A8C | #8A96A5 |

Thresholds are Pulso's own convention (documented in the Science screen), not a clinical cut-off.
Use `data-band="low|mid|high|none"` to bind `--band`, `--band-fg`, `--band-soft`. Fills are for
shapes (≥3:1 on card), `--band-fg` for text (≥4.5:1). The band label is always rendered beside the colour.

### 3.2 Domain, stage and zone colours

- Domains: recovery = band colour, strain `--domain-strain` (violet), sleep `--domain-sleep` (blue),
  heart `--domain-heart` (rose), HRV `--domain-hrv` (teal), activity `--domain-activity` (amber).
- Sleep stages: Awake `--stage-awake` (amber), Light `--stage-light`, Deep `--stage-deep` (darkest blue),
  REM `--stage-rem` (violet). Hypnogram rows are also vertically ordered (Awake top, Deep bottom), so
  stage reads from position without colour.
- HR zones Z1–Z5 (share of HRmax): `--zone-1` slate, `--zone-2` cyan, `--zone-3` green, `--zone-4` orange,
  `--zone-5` red. Zone name and range printed in legends.

`data-domain="sleep|recovery|strain|heart|hrv|activity|neutral"` binds `--domain` and `--domain-soft`
(13 % wash); `neutral` follows the accent. Cards fade the wash from their top edge. On that wash the
domain icon is 6.0–7.8:1 (dark) and 3.5–5.2:1 (light), muted text 5.6–6.3:1.

### 3.3 Contrast checks (WCAG 2.x, computed)

Main text pairs, ratio on each background (AA needs 4.5:1 for text, 3:1 for graphics and large text):

| Pair | bg | surface-1 | surface-2 |
|---|---|---|---|
| Dark `--text` #E8EDF3 | 16.3 | 15.2 | 13.6 |
| Dark `--text-muted` #9AA7B6 | 7.8 | 7.3 | 6.6 |
| Dark `--text-faint` #8190A2 | 5.9 | 5.5 | 4.9 |
| Dark `--accent` #5CC8D7 | 9.8 | 9.1 | 8.2 |
| Dark band text low/mid/high | 7.7 / 10.8 / 10.0 | 7.1 / 10.1 / 9.3 | 6.4 / 9.0 / 8.4 |
| Dark strain #A99BFF / sleep #7FA8FF | 8.1 / 8.2 | 7.5 / 7.6 | 6.7 / 6.8 |
| Light `--text` #101820 | 16.7 | 17.9 | 15.9 |
| Light `--text-muted` #4A5766 | 6.9 | 7.4 | 6.6 |
| Light `--text-faint` #5A6676 | 5.4 | 5.8 | 5.2 |
| Light `--accent` #0B6E7F | 5.5 | 5.9 | 5.3 |
| Light band text low/mid/high | 6.1 / 6.6 / 6.1 | 6.5 / 7.1 / 6.5 | 5.8 / 6.3 / 5.8 |
| Light strain #5B47D6 / sleep #2F5FD0 | 5.9 / 5.3 | 6.3 / 5.7 | 5.6 / 5.1 |

Text on the accent button: dark #06222A on #5CC8D7 = 8.4; light #FFFFFF on #0B6E7F = 5.9.
Graphic fills on `--surface-1` (need 3:1): dark bands 7.1 / 10.1 / 9.3, zones 4.6–9.5, stages 4.0–7.8,
`--band-none` 4.1; light bands 4.7 / 3.3 / 4.1, zones 4.3–5.0 (Z4 4.0), stages ≥3.9 (awake 3.3), `--band-none` 3.0.
Card borders are decorative (1.9–2.1:1); interactive controls use `--border-strong` or a visible fill.
Re-run the computation (relative luminance per WCAG) whenever a token changes.

## 4. Typography

System stack `--font-sans`; numerals use `font-variant-numeric: tabular-nums` everywhere a value updates.
Mono (`--font-mono`) only for identifiers and formulas.

| Style | Size / line-height | Weight | Use |
|---|---|---|---|
| Hero number | 48 px / 1.1 | 680 | Ring centre, headline values |
| Title (page) | 32 px / 1.1 | 680 | Page h1 |
| Section | 24 px / 1.3 | 560 | h2 |
| Card title | 18 px / 1.3 | 560 | h3 |
| Body | 15 px / 1.5 | 400 | Prose, explainers (max 68 ch) |
| Label | 13 px / 1.3 | 560 | Captions, uppercase tracking 0.08em for eyebrows |
| Micro | 12 px / 1.3 | 400 | Axis ticks, units (never below 12 px) |

Respect browser font-size: sizes are in rem; layouts must survive 200 % zoom.

## 5. Spacing, radius, elevation, layout

- Spacing scale 4/8/12/16/24/32/48/64 px (`--space-1…8`). Card padding 20 px desktop, 16 px mobile; gap 16–24 px.
- Radius: 8 (chips, inputs), 16 (cards), 20 (drawer, sheets), pill (badges, segmented controls).
- Elevation: resting cards use surface, hairline border and a soft shadow (`--shadow-1`); popovers,
  tooltips `--shadow-2`; drawer `--shadow-3`. Elevation is expressed by lighter surface in dark.
- Grid: 12 columns, gutter 24 px, content max 1240 px, centred. Breakpoints: ≥1280 desktop, 768–1279 tablet
  (sidebar collapses to 72 px icons), <768 mobile (bottom tab bar). Touch targets ≥44 px on mobile.

## 6. Motion

- A screen's content rises 6 px and fades in once (220 ms); nav icons grow slightly on hover.
- Durations 120 / 220 / 600 ms; easing `--ease-out`. Rings animate from 0 to value once on first paint
  (600 ms); charts do not animate on data refresh. Drawer slides 220 ms; skeletons pulse at 1.6 s.
- `prefers-reduced-motion: reduce`: all durations collapse to ~0, rings render at final state, skeletons are
  static, no parallax or auto-scrolling. No motion conveys information that is not also static.
- Nothing flashes more than 3 times per second.

## 7. Accessibility

- WCAG 2.2 AA target. Contrast as in 3.3. Visible focus: 2 px `--focus-ring` outline, 2 px offset, on every
  interactive element; never `outline: none` without replacement.
- Fully keyboard operable: skip link ("Skip to content") first in tab order; sidebar is a `<nav>` with
  `aria-current="page"`; drawer traps focus, closes on Esc, returns focus to the trigger; date pickers
  and segmented controls are arrow-key navigable (roving tabindex).
- Charts: each has a text summary (`aria-label` or caption: range, min, max, mean) and a "View data as
  table" toggle. Rings: `role="img"` with label "Recovery 72 of 100, High". Hover tooltips also appear on
  keyboard focus of a chart (arrow keys move the cursor, Home/End jump).
- Every chart with a time axis says **when** at the cursor, in one tooltip (`ChartTip`): first line the
  moment from `formatMoment`, second line the value or "no data". Intraday: "Sat 26 Dec 2026, 14:05"
  in the profile zone (seconds when samples are under 60 s apart; a range for 5-min windows). Daily:
  "Sat 26 Dec 2026", formatted in UTC so a calendar date never shifts. Aggregated: "1–31 Dec 2026" or
  "28 Dec 2026 – 3 Jan 2027".
  - Pointer: hover. Touch: tap or drag along the chart (vertical swipes still scroll); the tip stays
    after the finger lifts and closes on a press elsewhere. Keyboard: arrows, Home/End; only these
    moves are announced (`aria-live="polite"`). Escape closes it. It never leaves the plot sideways.
  - Sparklines and the 14-night strip add no focus stop inside another control: a sparkline carries a
    screen-reader summary with its date range, a night link names its date and shows the tip on focus.
  - Rings, zone bars, stage and sleep-metric bars, the validation panel and reference lines have no
    time axis and no tip.
- Status uses icon + text + colour. Respect `prefers-color-scheme`, `prefers-reduced-motion` and
  forced-colors (rings and bars keep a `CanvasText` outline).
- Language `lang="en"`; units spelled for screen readers ("beats per minute" via `aria-label` where the
  abbreviation is ambiguous).

## 8. Component specs

Each component receives data via props and renders its own empty, loading and error state.

### 8.1 App shell
- Desktop: left sidebar 232 px, its background spanning the whole page height while the content inside is
  sticky: wordmark, nav items in four labelled groups (Daily: Overview, Sleep,
  Vitals, HRV & Recovery, Activity & Load; Over time: Trends, History, Reports; Log: Journal; Setup: Alarms,
  Science, Data & Sync), sync status chip pinned at the bottom. Tablet replaces the group labels with rules.
  The document title is "<page> · Pulso". Each item's icon takes its domain colour. Active item: domain wash
  background, 3 px domain bar, `aria-current`. Top bar inside content: page title, date navigator
  (◀ date ▶ + "Today"), theme toggle (System/Dark/Light).
- Tablet: sidebar collapses to 72 px icons with tooltips. Mobile: top bar (title, date) + bottom tab bar
  (Overview, Sleep, Recovery, Strain, More) 64 px; "More" opens a sheet with the remaining pages; it shows as current on those pages and closes on Escape,
  an outside tap or any navigation. Mobile date buttons are 44 px.
- Content scrolls; sidebar and tab bar do not. Max content width 1240 px.

### 8.2 Metric card
Surface-1, radius 12, padding 20. Anatomy: eyebrow label (13 px muted, with domain icon) · value (hero or
24 px) with unit · delta vs personal baseline (▲/▼ + number, never colour-only) · optional sparkline ·
quality badge · "Why" icon button (opens the explainer). Whole card is a link when it has a detail page
(focus ring on the card). States: loading skeleton, empty ("—" + reason), insufficient data (see 8.12).

### 8.3 Ring / gauge
SVG, 12 px stroke (hero 14 px), round caps, track `--surface-2`. Sizes: hero 176 px, compact 96 px, mini 40 px.
Value arc uses `--band` (recovery) or domain colour (strain, sleep). Strain ring is 0–21 mapped to 270°
(open gauge); recovery and sleep performance are 360°. Centre: value (tabular) + caption. No data: dashed
track in `--band-none` with "Calibrating n of N nights". Animates once (600 ms), instant under reduced motion.

### 8.4 Sparkline
Inline SVG, 28–40 px high, 1.5 px stroke in domain colour, last point marked with a 3 px dot, optional
baseline band as `--chart-baseline`. No axes; `aria-hidden` when the adjacent text carries the value.
Gaps (missing days) break the line; they are not interpolated.

### 8.5 Timeline chart (per-second HR, uPlot)
- Canvas via uPlot, x = time of day (local), y = bpm (auto range, padded 5 bpm). Line 1.5 px `--domain-heart`;
  zone bands are horizontal background strips (alpha 0.10) at the user's zone boundaries, labelled Z1–Z5 at the
  right edge. Gaps in coverage (no samples >30 s) render as breaks with a hatched "no data" band.
- Overlays: workouts/activity as shaded vertical spans with label; sleep window as `--stage-light` 8 % span;
  RHR as a dashed horizontal rule labelled "Resting HR".
- Interaction: cursor crosshair + tooltip (time, bpm, zone); wheel/drag-select zoom, double-click reset;
  keyboard: ←/→ move 1 min (Shift: 10 min), Home/End. Downsampling to ≤2 000 points per pixel column using
  min/max buckets so peaks are preserved. Grid `--grid-line`, ticks 12 px `--text-faint`.
- Height 320 desktop, 220 mobile; range selector strip (overview) below on desktop only.

### 8.6 Hypnogram
Horizontal step chart, four rows top to bottom: Awake, REM, Light, Deep (a Pulso convention; labelled at the
left). Bars use stage colours, 14 px high, 2 px gap, time axis from bed time to wake time. Below it: stage
duration summary chips (minutes and %). Labelled "Estimated from heart rate and movement" with a quality
badge; hover/focus shows stage, start, duration. Mobile: same chart, labels collapse to initials.

### 8.7 Trend chart with baseline band
uPlot line + points for the daily value; the personal baseline is a shaded band (mean ± 1 SD of the trailing
window per docs/science.md) in `--chart-baseline` with a median line `--chart-baseline-line`. Points outside
the band are filled; inside are hollow. Range toggle 7 / 30 / 90 days (segmented control). Missing days are
gaps. Tooltip: date, value, delta vs baseline, quality. Legend explains band semantics in text.

### 8.8 Stat tile
Compact (min 148 px wide): label, value + unit, one-line context ("vs 60 bpm baseline"). 16 px padding,
radius 12, no sparkline. Used in grids of 2 (mobile) or 4–6 (desktop).

### 8.9 Quality badge
Pill, 12 px label with leading icon: **Good** (check, `--status-ok`), **Partial** (half-circle,
`--status-warn`), **Low** (triangle, `--status-error`), **Estimate** (tilde, `--status-info`),
**Calibrating** (dashed circle, neutral). Background = status colour at 14 % alpha, text = status fg.
Tooltip/title explains the cause ("Strap worn 61 % of the night"). Never colour-only.

### 8.10 "Why this number" drawer
Right drawer 420 px desktop, bottom sheet 85 vh mobile, radius 20, `--shadow-3`, scrim `--surface-overlay`.
Dialog semantics (`role="dialog"`, labelled by title), focus trap, Esc/scrim close. Sections in order:
1. **Value and meaning** — plain-language sentence with the day's value and band.
2. **How it is calculated** — formula, inputs used today (with coverage), personal baseline window.
3. **Method and citation** — author, year, DOI link rendered as text (opens in the system browser; the app
   itself makes no network calls).
4. **Valid range and limitations** — plain language; "estimate" and "not a medical device" statement.
5. **Contributors** — for composites (recovery, sleep performance): component values and weights, marked
   "Pulso convention".
Footer: "Open in Science" link to the metric's anchor.

### 8.11 Sync status
The status pill reads watcher state without requesting live heart rate. It shows the strap as away,
visible, connecting, syncing, live, or in error. State older than 120 seconds shows watcher off.
Sync progress counts received blocks; the strap provides no total for a percentage.
The label remains visible, and the pill opens **Live**. Stored battery and sync times remain
historical observations, not proof of a current connection.

The optional Omarchy bar button follows the same phases. Its popup shows battery, sync times,
and available stored daily metrics. A middle click opens the app. The bar never requests live streaming.

### 8.12 Empty and insufficient-data states
- **Empty (no data at all)**: centred card, illustration, title ("No data yet"), one sentence, primary
  action ("Sync strap" or "Import data").
- **Insufficient**: the card keeps its layout, value shows "—", caption states the reason and the threshold
  ("Needs 4 h of sleep data; found 1 h 20 min") plus quality badge **Calibrating**/**Low**.
- **Baseline building**: "Calibrating 5 of 14 nights" with progress bar; metric shown but flagged **Estimate**.
- **Error**: inline message with retry button; never a blank panel.
- **Long caveats**: show the cause that applies now; put the rest of the limits, and lists of metrics without
  values, behind a disclosure.
- **Empty period**: offer the control that leads to data (Reports: "Show the current week/month").
- Daily charts use whole-day ticks, so a date is never printed twice.
- Loading: skeletons matching final geometry (no layout shift).

## 9. Screens

All screens: page header (title, date navigator), content grid below. Desktop grid 4 columns at 1440 px
(content 1240 px max, sidebar 232 px); mobile single column at 390 px with 16 px side padding.

### 9.1 Today
- **1440**: row 1 — hero card spanning 4 cols: three rings (Recovery 176 px with band label, Sleep
  performance, Strain 0–21) with captions and deltas; right of them a 2-line "Today in one sentence"
  summary. Row 2 — 4 metric cards: Resting HR, HRV (RMSSD), Respiratory rate, Sleep duration, each with a
  7-day sparkline and baseline delta. Row 3 — left 2 cols: day HR timeline (compact, 220 px); right 2 cols:
  Insights list (max 4 items, each with metric chip and "Why" link). Footer: data coverage + sync chip.
- **390**: hero card (recovery ring 144 px centred, sleep + strain rings 80 px side by side below); vitals as 2×2
  stat tiles; HR timeline 220 px; insights as stacked cards; bottom tab bar.
- Insights are rule-based, factual ("HRV 14 % below your 30-day baseline"), never advice or diagnosis.

**Overview (parity PU1), supersedes the Today layout above where they differ.** The screen is titled
"Overview". Its first card has three dials in the order Recovery (UI name of `readiness_score`), Strain
(open 270 degree gauge, 0–21) and Sleep (`sleep_component`: share of the sleep target). Each has a band
label (all three stay in this order, above the four vitals, also when one is empty; a calibrating dial
also states the next step), the difference from the 28-day median of the metric's own trend (a Pulso display convention;
"Baseline building n of 14 days" before that; no comparison for the strain of an unfinished day), a
quality badge and "Why". Empty dials say why: "Calibrating n of 5 nights" (recovery, science.md 9.2),
"Not available" (signal unusable) or "No data". Below: heart-rate timeline and last sleep, the four
vitals, insights and data quality. Mobile: Recovery on its own row, Strain and Sleep side by side;
bottom bar Overview, Sleep, Recovery, Strain, More.

When the configured strap's last COMPLETE sync is older than 24 h, show a current
"Sync overdue" banner above the day's content, including on days without data.
Use `--status-warn`, elapsed whole hours and an "Open Data & Sync" link; ask the
owner to bring the strap near the PC and keep it nearby until sync finishes.
This is current collection status, independent of the selected date. Partial or
running syncs retain the banner; a complete sync clears it. Unknown age does not
produce a fabricated warning. See `api.md` for the freshness contract and rationale.

Band names are Pulso conventions, not medical categories: Recovery Low 0–33, Moderate 34–66, High
67–100 (§3.1); Strain Light below 7, Moderate 7 to below 14, High 14 and above; Sleep Short below 70,
Fair 70 to below 90, Full 90 and above.

### 9.2 Sleep
- **1440**: header with night selector (◀ night ▶) and sleep window. Row 1 — 4 stat tiles: Time asleep,
  Efficiency, Sleep need/performance (Pulso convention), Regularity. Row 2 — hypnogram full width
  (height 200) with stage summary chips. Row 3 — left 2 cols: stage distribution bars vs personal 30-night
  median; right 2 cols: overnight HR + HRV line (shared time axis with hypnogram). Row 4 — 14-night
  duration trend with baseline band.
- **390**: tiles 2×2, hypnogram (scroll-free, labels initials), stage bars, overnight HR chart, trend.
- Stages carry the **Estimate** badge and a one-line limitation under the hypnogram.

### 9.3 Heart
- **1440**: header (day selector). Row 1 — stat tiles: Resting HR, Min, Max, Mean HR, Time in zones ≥Z3.
  Row 2 — full-width timeline chart (320 px) with zones, sleep and activity overlays, range strip. Row 3 —
  left 2 cols: HR zone distribution (horizontal stacked bar + minutes per zone, zones defined from HRmax
  with the formula shown); right 2 cols: RHR 30-day trend with baseline band.
- **390**: tiles 2×N, timeline 220 px with horizontal pinch zoom, zone list as rows with mini bars, RHR trend.

### 9.4 HRV & Recovery
- **1440**: Row 1 — left 2 cols: Recovery ring (176 px) + band label + "Why" ; right 2 cols: contributor
  breakdown (HRV, RHR, respiratory rate, sleep) as four horizontal bars with weights and baseline deltas.
  Row 2 — HRV (RMSSD) 30-day trend with baseline band (full width, 280 px). Row 3 — RHR trend and
  respiratory-rate trend side by side. Row 4 — recovery history strip: 30 daily dots coloured by band with
  labels in the tooltip, plus a text list for assistive tech.
- **390**: ring, contributors as stacked bars, trend charts stacked (220 px), history strip scrolls horizontally.
- Before baseline is established: ring in calibrating state, charts show raw values with the "Estimate" badge.

### 9.5 Activity & Load
- **1440**: Row 1 — Strain ring (0–21) + 3 tiles: Active minutes (MVPA), Zone ≥Z3 time, Estimated energy
  (labelled estimate). Row 2 — activity timeline (HR with workout spans, 280 px); Row 3 — workouts table
  (start, duration, avg/max HR, strain, zone bar; sortable, keyboard navigable) left 2 cols, 7-day load
  chart (daily strain bars + acute:chronic ratio line, optimal-range band) right 2 cols. Row 4 — VO2max
  estimate tile with trend and **Estimate** badge.
- **390**: ring + tiles 2×2; timeline; workouts as stacked cards; load chart; VO2max tile.

### 9.6 Trends (7 / 30 / 90 days)
- **1440**: sticky controls: range (7/30/90), metric group (All, Recovery, Sleep, Activity, Body) and a
  Series selector (all in the group, or one series full width at 300 px). 2-column grid of trend charts with
  baseline bands: Recovery, HRV, RHR, Respiratory rate, Sleep performance, Sleep duration, Sleep efficiency,
  Strain, Active minutes, VO2max, Skin index (relative), Stress (load while still). Each chart card shows
  latest value, delta vs previous period, quality badge and coverage ("27 of 30 days"); Pulso conventions
  and the uncalibrated skin index are labelled under the chart. An empty card states the reason. Bottom:
  circadian rhythm card (sleep midpoint and regularity across the range).
- **390**: single column, charts 200 px; segmented control sticks below the top bar.

### 9.7 Science
- **1440**: left rail (240 px) table of contents of metrics; right: one section per metric with fixed
  structure: *What it measures* · *Formula* (mono block) · *Inputs* · *Valid range* · *Citation* (author,
  year, DOI) · *Limitations* · *Pulso convention* flag where it is our own composite. Sticky anchor links
  match the "Why" drawer links. Top: disclaimer "Pulso is not a medical device; estimates only".
- **390**: ToC collapses to a select at the top; sections stack; formula blocks scroll horizontally.
- Each metric section is a closed disclosure; the contents, the select and a `#anchor` open it.
- Content is generated from docs/science.md metadata so the app and the doc cannot drift.

### 9.8 Data & Sync
- **1440**: Row 1 — device card (name, firmware, battery, last seen; no MAC/serial shown), sync status with
  "Sync now" button, last sync result, history log (last 10 syncs: time, records, duration, outcome).
  Row 2 — coverage: 90-day calendar heatmap (day cell = hours of data, 4 levels + empty, with text values
  in tooltip and table toggle) and a gap list. Row 3 — import card (choose a local export file, progress,
  result summary) and data location (path, size, "Export CSV", "Delete all data" behind a typed
  confirmation). Row 4 — profile/settings form: age, sex, height, weight, HRmax (auto/manual), units,
  theme; each field with the reason it is needed.
- **390**: cards stacked; heatmap 13 weeks × 7 rows with 24 px cells; forms single column, 44 px inputs.
- Destructive actions use `--status-error` text button, a confirmation dialog, and are never primary.
- The sync card repeats Overview's current "Sync overdue" banner using the same
  status API fields, warning colour and completion rule.

### 9.9 Journal (PU10)

Use the shared date navigator and two stacked cards. Daily habits lists named fieldsets with
Yes, No and Unknown buttons (44 px targets, pressed state, keyboard focus); one tap saves an
answer with an announced confirmation. Add a habit inline, retaining the name on errors.
Self-reported answers are labelled and need no sensor data. Next-day associations lists each
habit's eligible Yes/No counts and quality badge. Below eight outcomes per group, show the
unavailable reason. Above the gate, show the mean difference and both means in readiness
points, with rank effect size and exploratory p in the expandable Why explanation. Print
“Association, not cause” and “Pulso convention”; no significance ranking or recommendations.
On mobile, controls wrap and long names break without horizontal scrolling.

### 9.11 Day events (in Journal and Overview)

The Journal orders day events, habits, associations, sleep diary and cycle log. One button each
for Sleep, Nap, Sex, Car, Company and every journal habit. Today a tap saves the current time and
offers "Add details"; on a past day, and for naps, it opens a form that asks for the time. Naps use
the manual-naps routes. Every row has Edit and Delete; the last change can be undone for ten seconds
(a restored entry keeps its id and revision). Buttons are disabled while saving. Escape closes the
form and returns focus. A revision conflict reloads the list and keeps the draft.

Overview adds, independently of sensor data: the quick log with the three latest entries, confirmed
sessions linking to Activity, and, on today only, pending vaccines and the next visit.

### 9.12 Health record

`/health-record` (Log group, `g e`, no date navigator). Agenda first, then vaccines, conditions,
exposures, tests, medication, allergies, visits and questions as collapsible sections with a local
search. Each entry shows its source and information date; verification (Documented, Self-reported,
Unverified) is shown apart from the vaccine status. Missing values read "Unknown". Deleting asks for
confirmation. Errors keep the draft.

### 9.13 Heart-rate timeline marks

Overview, Vitals and Activity draw sessions and logged events: intervals as bands, instants as
lines, clipped to the plotted range, with unconfirmed sessions named "Candidate". A disclosure below
the chart lists them as text. A session flagged `context_conflict` reads "Overlaps an event you
logged" and offers a review; no sport is suggested.

### 9.14 Discreet mode

A "Discreet" toggle in the top bar replaces the whole app with a neutral cover: screens, forms,
charts, dialogs and navigation are unmounted and the document title is just "Pulso". Only the
on/off flag is stored, in the browser. It hides the screen; it is not a lock.

## 10. Implementation notes

- Import `styles/tokens.css` once in `main.tsx`; component CSS only references tokens.
- Charts read colours at mount via `getComputedStyle(document.documentElement)` and re-read on theme change.
- Provide a `<ThemeToggle>` writing `data-theme` to `<html>` and `localStorage`; "System" removes the attribute.
- Visual QA per screen at 1440×900 and 390×844, both themes, with loading, empty, insufficient and error
  states, keyboard-only pass, and `prefers-reduced-motion` on.

### 9.10 Cycle log (PU13, within Journal)

A separate Journal card uses the shared selected date, an explicitly labelled cycle-day input,
Save and Delete entry controls, self-reported badge, inline errors and announced saves. No
profile/sex gate. Below it, two aligned sensor plots share dates and manual day markers, with
separate labelled units (RHR bpm, skin index °C). Expandable daily rows expose each source's
quality and Why explanation, with unknown entries and unavailable reasons preserved. Use
existing tokens, 44 px controls and responsive SVG; no horizontal page overflow at 390 px.
A Why disclosure states the Pulso display convention and absence of inference.

## Missing values: cause and next step (IDEA-09)

Every null value shows two short lines: the cause and `Next:` with one concrete step.

- The cause is the server's first reason that is not a method or validation label
  (`causeOf` in `web/src/api/reasons.ts`). Without one, the UI says the cause was not recorded.
- The step comes from one table keyed by reason code. A code without an entry says no step is
  known; a cause is never inferred from the data in the browser.
- Baseline waits show a count when the server can compute it: recovery calibration nights, and
  `details.days_until_available` for sleep debt, 7-day shortfall, the HRV and resting-HR
  deviations and the skin-temperature deviation. It is a lower bound that assumes no more gaps.
- `GapNote` renders the pair (cards, tiles, dials, "Why this number"); views that only hold a
  series (empty trend charts, the history table) use the reason stored for the period's last day.
- "Why this number" stays on every metric, with or without a value.

## Live screen axis

The heart-rate chart starts at the first sample received and grows until it holds 5 minutes, then slides
(at least 30 s wide; below 150 s the ticks show seconds).

## Live mode and alarms

**Live** requests an event stream while the screen is mounted. It shows current HR only when
the sample is at most 10 seconds old. The chart keeps up to five minutes and breaks across gaps.
Recent R-R intervals list at most 20 values in milliseconds. Waiting, syncing, disconnected,
and watcher-off states give a reason instead of a fabricated value. A battery-use note explains
that leaving the screen ends the request; the watcher allows a 90-second heartbeat expiry.

**Alarms** contains the alarm schedule and controls to save, enable, disable, delete,
arm, and test alarms. The Overview shows the next alarm. Saving updates the local schedule and then tries to arm the next alarm.
The test buzz also contacts the strap. Status distinguishes the local armed record from
pending or failed writes. Explain that the strap holds one time and cannot confirm it by read-back.
Recurring alarms need the PC to see the strap again before the next occurrence can be armed.
