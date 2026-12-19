---
name: Lickles ops
description: A sales-call demo of a quick-commerce ops tool where every number is in rupees and every alert ends in an action.
colors:
  leaf-900: "#17352B"
  leaf-800: "#1F4537"
  leaf-700: "#2F7D5B"
  leaf-600: "#276B4E"
  leaf-200: "#CFDDD4"
  leaf-150: "#DCE7E0"
  leaf-100: "#EEF3EF"
  leaf-50: "#F6F9F7"
  muted: "#56655E"
  line: "#E1E9E4"
  chili: "#E0482B"
  chili-ink: "#B5321A"
  chili-50: "#FBE6E1"
  turmeric: "#F2B33D"
  turmeric-ink: "#7A5100"
  turmeric-50: "#FDF1D6"
  ok-ink: "#1F5C41"
  ok-50: "#DCEBE2"
  white: "#FFFFFF"
typography:
  display:
    fontFamily: "Figtree, system-ui, -apple-system, sans-serif"
    fontSize: "52px"
    fontWeight: 800
    lineHeight: 1.05
    letterSpacing: "-0.02em"
    fontFeature: "tnum"
  figure:
    fontFamily: "Figtree, system-ui, -apple-system, sans-serif"
    fontSize: "34px"
    fontWeight: 800
    lineHeight: 1.1
    fontFeature: "tnum"
  headline:
    fontFamily: "Figtree, system-ui, -apple-system, sans-serif"
    fontSize: "30px"
    fontWeight: 800
    letterSpacing: "-0.01em"
  money:
    fontFamily: "Figtree, system-ui, -apple-system, sans-serif"
    fontSize: "23px"
    fontWeight: 800
    fontFeature: "tnum"
  title:
    fontFamily: "Figtree, system-ui, -apple-system, sans-serif"
    fontSize: "20px"
    fontWeight: 800
    letterSpacing: "-0.01em"
  alert-title:
    fontFamily: "Figtree, system-ui, -apple-system, sans-serif"
    fontSize: "19px"
    fontWeight: 700
    lineHeight: 1.3
  body:
    fontFamily: "Figtree, system-ui, -apple-system, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.45
    fontFeature: "tnum"
  body-sm:
    fontFamily: "Figtree, system-ui, -apple-system, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "Figtree, system-ui, -apple-system, sans-serif"
    fontSize: "13px"
    fontWeight: 700
  mono:
    fontFamily: "ui-monospace, SF Mono, Menlo, monospace"
    fontSize: "13.5px"
    fontWeight: 400
    lineHeight: 1.55
rounded:
  bar: "4px"
  badge: "7px"
  sm: "8px"
  tab: "9px"
  control: "10px"
  card: "12px"
  panel: "14px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  panel-x: "28px"
  page-x: "48px"
components:
  panel:
    backgroundColor: "{colors.white}"
    rounded: "{rounded.panel}"
    padding: "24px 28px"
  top-bar:
    backgroundColor: "{colors.leaf-900}"
    textColor: "{colors.white}"
    height: "64px"
    padding: "0 32px"
  tab:
    textColor: "{colors.leaf-200}"
    rounded: "{rounded.tab}"
    padding: "8px 14px"
  tab-current:
    backgroundColor: "{colors.leaf-700}"
    textColor: "{colors.white}"
  button-primary:
    backgroundColor: "{colors.leaf-900}"
    textColor: "{colors.white}"
    rounded: "{rounded.control}"
    height: "42px"
    padding: "0 16px"
  button-primary-hover:
    backgroundColor: "{colors.leaf-800}"
  button-urgent:
    backgroundColor: "{colors.chili}"
    textColor: "{colors.white}"
    rounded: "{rounded.control}"
    height: "42px"
    padding: "0 16px"
  button-urgent-hover:
    backgroundColor: "#C93C21"
  button-go:
    backgroundColor: "{colors.leaf-700}"
    textColor: "{colors.white}"
    rounded: "{rounded.control}"
    height: "42px"
    padding: "0 16px"
  button-go-hover:
    backgroundColor: "{colors.leaf-600}"
  button-ghost:
    backgroundColor: "{colors.leaf-100}"
    textColor: "{colors.leaf-900}"
    rounded: "{rounded.control}"
    height: "42px"
    padding: "0 16px"
  button-ghost-hover:
    backgroundColor: "{colors.leaf-150}"
  button-small:
    rounded: "{rounded.sm}"
    height: "34px"
    padding: "0 12px"
  button-big:
    height: "50px"
    padding: "0 22px"
  done-chip:
    backgroundColor: "{colors.ok-50}"
    textColor: "{colors.ok-ink}"
    rounded: "{rounded.sm}"
    height: "34px"
    padding: "0 12px"
  question-chip:
    backgroundColor: "{colors.ok-50}"
    textColor: "{colors.ok-ink}"
    rounded: "{rounded.pill}"
    height: "34px"
    padding: "0 14px"
  question-chip-hot:
    backgroundColor: "{colors.chili-50}"
    textColor: "{colors.chili-ink}"
  question-chip-selected:
    backgroundColor: "{colors.leaf-900}"
    textColor: "{colors.white}"
  pill-red:
    backgroundColor: "{colors.chili-50}"
    textColor: "{colors.chili-ink}"
    rounded: "{rounded.pill}"
    height: "24px"
    padding: "0 10px"
  pill-amber:
    backgroundColor: "{colors.turmeric-50}"
    textColor: "{colors.turmeric-ink}"
    rounded: "{rounded.pill}"
    height: "24px"
    padding: "0 10px"
  pill-green:
    backgroundColor: "{colors.ok-50}"
    textColor: "{colors.ok-ink}"
    rounded: "{rounded.pill}"
    height: "24px"
    padding: "0 10px"
  pill-grey:
    backgroundColor: "{colors.leaf-100}"
    textColor: "{colors.muted}"
    rounded: "{rounded.pill}"
    height: "24px"
    padding: "0 10px"
  sample-badge:
    backgroundColor: "{colors.turmeric}"
    textColor: "{colors.leaf-900}"
    rounded: "{rounded.badge}"
    padding: "5px 10px"
  input:
    backgroundColor: "{colors.white}"
    rounded: "{rounded.control}"
    height: "42px"
    padding: "0 12px"
  query-block:
    backgroundColor: "{colors.leaf-900}"
    textColor: "#E4EEE8"
    typography: "{typography.mono}"
    rounded: "{rounded.control}"
    padding: "14px 16px"
  toast:
    backgroundColor: "{colors.leaf-900}"
    textColor: "{colors.white}"
    rounded: "{rounded.card}"
    padding: "14px 18px"
---

# Design System: Lickles ops

## Overview
**Creative North Star: "The Leak Ledger"**

The whole product is a ledger of where rupees are leaking, read aloud over a screen share. It wears the pitch deck's Leaf and Chili: a dark leaf header, a pale leaf ground, and white panels that sit on one soft ambient shadow. Everything inside a panel is divided by hairlines, never by nested cards, so the eye moves down a list of rows the way it would down a ledger page.

Color carries meaning, not decoration. Chili is the color of money lost or at risk, and the one urgent action next to it. Leaf green is OK, selected, done and growth. Turmeric is the label that says "this is sample data" and the tint for warnings. Figures are large, heavy and set in tabular numerals so a ₹ total read in a shrunk video window is still legible, and so a number that recounts in place does not jitter.

The signature is the leak counter: when the data changes, the ₹-at-risk total recounts to its new value, the alert rows slide to their new order, and rows whose content changed flash a pale wash (green when their money at risk fell, chili when it rose or the row is new), so cause and effect are visible on the call. The world refuses the category's grid of same-size KPI tiles over a chart; the most important number leads and is bigger than everything else.

**Key Characteristics:**
- Dark leaf top bar, pale leaf ground, white panels with one ambient shadow.
- Chili spent only on rupees lost or at risk and the urgent action beside them.
- Figtree throughout, weight 800 for every figure, tabular numerals everywhere.
- Rows divided by 1px hairlines inside panels; no cards inside cards.
- Data changes are shown, not just applied: recount, reorder, flash.

## Colors
A deep forest green system with one hot red reserved for money and one warm yellow reserved for labels and warnings.

### Primary
- **Dark Leaf** (#17352B): top bar, primary buttons, toast, query block, selected chip, and all body ink. It is both the brand surface and the text color.
- **Leaf** (#2F7D5B): the current tab, "go" buttons (Fetch now), focus borders on inputs, checkbox and slider accents, links, positive growth figures and the "make" decision.
- **Leaf Hover tones** (#1F4537, #276B4E): hover states for Dark Leaf and Leaf buttons only.

### Secondary
- **Chili** (#E0482B): the leak total, the top alert's ₹ figure, the Pause ads button, the alert count badge on the Alerts tab, negative fact values, and loss bars in charts.
- **Chili Ink on Chili Wash** (#B5321A on #FBE6E1): out-of-stock pills, out-of-stock table cells, the one "hot" question chip, rising-leak deltas and negative profit text.

### Tertiary
- **Turmeric** (#F2B33D): the sample-data badge fill, the brand word "ops", text selection, the focus ring, and emphasised words inside the toast.
- **Turmeric Ink on Turmeric Wash** (#7A5100 on #FDF1D6): near-expiry and PO-at-risk pills, mixed fetch results, and warning boxes.

### Neutral
- **Pale Leaf** (#EEF3EF): page ground, ghost buttons, grey pills, segmented control track.
- **Leaf Mist** (#F6F9F7): table row hover, message box, drop zone hover.
- **Sage** (#CFDDD4): input borders, header rules under table heads, inactive tab text on the dark bar.
- **Hairline** (#E1E9E4): every row divider and panel-internal rule.
- **Grey Green** (#56655E): secondary text, sub-heads, labels, column heads.
- **OK Green on OK Wash** (#1F5C41 on #DCEBE2): fresh portal pills, done chips, question chips, falling-leak deltas, the changed-row flash when the risk fell.

### Named Rules
**The Chili Budget Rule.** Chili means rupees lost or at risk, the single urgent action next to them, or the count of alerts that carry them. If a red element on screen is not money, a loss, the alert count, or the action that stops a loss, it is wrong.

**The Turmeric Label Rule.** Solid turmeric marks what the viewer must not mistake: the sample-data badge, selection and the keyboard focus ring. Warnings use only its wash (#FDF1D6) with its ink (#7A5100), never the solid fill.

## Typography
**Display, Body and Label Font:** Figtree (self-hosted variable woff2, weights 300 to 900), falling back to system-ui. One family does everything; hierarchy comes from size and weight, not from a second face. **Mono:** ui-monospace, SF Mono, Menlo, only inside the query block that shows how an answer was computed.

The body sets `font-variant-numeric: tabular-nums` globally, so every number in the product aligns in columns and holds its width while recounting.

### Hierarchy
- **Display** (800, 52px, 1.05, -0.02em; 40px under 820px): the ₹-at-risk leak total only.
- **Figure** (800, 34px, 1.1): fact values on Grow sales; the sold-yesterday figure (28px) and what-if outcome cells (26px) sit just below it.
- **Headline** (800, 30px, -0.01em): page titles on secondary views.
- **Money** (800, 23px): the ₹ figure on each alert row, right aligned.
- **Title** (800, 20px, -0.01em): panel headings.
- **Alert Title** (700, 19px, 1.3): product and place on an alert row. The ask answer uses the same size at 600 with a 72ch measure.
- **Body** (400, 16px, 1.45): lists, portal rows, run steps, message text.
- **Body Small** (400, 15px): panel sub-heads, alert explanations, table cells, inputs, buttons (at 700).
- **Label** (700, 13px, Grey Green): table and plan column heads; pills use 12.5px at 700.

**The Heavy Figure Rule.** Every money or count figure that a viewer is meant to read is weight 800. Labels around it drop to 600 or 400 and Grey Green, so the figure is always the darkest, heaviest thing in its cell.

## Layout
A single centered column (max 1344px, 28px top and 48px side padding) under a 64px sticky top bar. The Today view stacks a full-width ask panel above a two-column grid: a fluid main column and a fixed 360px side column, 24px apart. Other views use a 2:3 split, a 400px form column beside a fluid result column, or a single stacked column; panels in a stack are 24px apart.

Inside panels the rhythm is 12 to 18px: 14px under a panel head, 16 to 18px of row padding, 8px between buttons and chips. Alert rows are a three-part grid (text, ₹ figure, 236px action column). Figure rows (facts, what-if outcomes) are equal columns divided by vertical hairlines, not boxed tiles.

Breakpoints: at 1180px every two-column grid collapses to one and padding drops to 24px; at 820px the top bar wraps with tabs on their own scrolling row, the Today grid moves above the ask panel, alert rows stack, and panel padding drops to 20px by 18px.

## Elevation & Depth
Mostly flat with tonal layering: pale leaf ground, white panels, dark leaf bar. Depth exists only to lift a panel off the ground and a toast off everything.

**Shadow Vocabulary**
- **Panel** (`0 1px 2px rgba(23,53,43,.06), 0 6px 18px rgba(23,53,43,.07)`): every white panel. Never on rows, chips or buttons.
- **Toast** (`0 10px 30px rgba(23,53,43,.25)`): the bottom-right toast only.
- **Segment thumb** (`0 1px 3px rgba(23,53,43,.12)`): the pressed button in a segmented control.
- **Focus halo** (`0 0 0 3px rgba(47,125,91,.18)`, 4px at .14 on the ask box): focused inputs.

**The One Lift Rule.** A panel is the only thing that floats. Inside it, structure comes from 1px hairlines (#E1E9E4) and 1.5px Sage rules under column heads.

## Shapes
Soft, friendly rounding that tightens as elements get smaller: panels 14px, the ask box, banners and toast 12px, buttons and inputs 10px, tabs 9px, small buttons and done chips 8px, the sample badge 7px, chart bars 4px. Anything that labels a state (pills, question chips, the alert count, deltas) is fully round (999px). Status dots and numbered step markers are circles. Borders are rare: 1.5px Sage on inputs, 2px Sage on the ask box, 2px dashed Sage on the drop zone.

## Components

### Buttons
Confident, solid and short. 42px tall (34px small, 50px big), 10px radius, 15px weight 700 text with an optional 20px stroke icon at 8px gap. Variants: Dark Leaf (default), Leaf (go, start a run), Chili (the urgent action only), Ghost (Pale Leaf fill, Dark Leaf text, for copy and clear). Hover darkens one step; active nudges down 1px; disabled drops to 45% opacity; loading drops to 70% and ignores pointer.

### Done chip
The resolved form of an action button: same 34px height and 8px radius as a small button, OK Wash fill, OK Ink text with a check icon ("PO BLK-2291 dispatched"). It replaces the button in place once the action is logged.

### Pills
24px, fully round, 12.5px weight 700. Red for out of stock, amber for near expiry and PO at risk, green for fresh or OK, grey for no data. One pill per alert, above its title.

### Question chips
34px fully round chips under the ask box: OK Wash with OK Ink, the leak question in Chili Wash, Dark Leaf when pressed. Hover deepens the wash.

### Inputs
42px, 1.5px Sage border, 10px radius, white fill. Hover darkens the border; focus turns it Leaf with a soft leaf halo and no outline. Selects carry an inline Dark Leaf chevron. The ask box is the big version: 2px border, 12px radius, 20px input text, search icon in Leaf, a Dark Leaf Ask button inside.

### Navigation
A 64px Dark Leaf bar: brand in white 800 with "ops" in turmeric, tabs in Sage 600 at 15px that turn white on hover and sit on a Leaf fill when current, a chili count badge on Alerts, then the sample badge and an Excel export link at the right.

### Segmented control
Pale Leaf track, 10px radius, 3px inset; buttons 32px, Grey Green 700 text; the pressed one turns white with Dark Leaf text and the segment thumb shadow.

### Query block
Dark Leaf, 10px radius, mono 13.5px in a pale leaf-white (#E4EEE8), pre-wrapped. Shows the query behind an answer when "show how" is opened.

### Toast
Dark Leaf, 12px radius, 16px weight 600 white text, turmeric for the key words, white underlined link. Slides up 20px and fades in over 250ms.

### Signature: the leak counter
The leak panel leads with the Display-size chili total, a label ("at risk today, in 5 alerts") and a fully round delta that is OK green when the leak shrank and chili when it grew. Under it, the top three alerts as hairline-divided rows. On every data change: the total counts from old to new over 900ms (1100ms when replayed on return to Today) with an ease-out quart; rows that moved slide from their old position over 420ms on `cubic-bezier(.16,1,.3,1)`; new rows fade in over 260ms; rows whose content changed flash OK Wash when their ₹ at risk fell and Chili Wash when it rose or the row is new, staggered 90ms per row, held 1.5s, then fade back over 1.2s. Under reduced motion the total and rows update instantly and only the flash remains.

## Do's and Don'ts

### Do:
- **Do** lead each screen with its single most important figure, larger and heavier than anything else (52px at 800 for the leak total).
- **Do** put every money value in rupees with Indian grouping (₹1,28,710) or lakh for totals (₹2.33 lakh), with a true minus sign (−) for negatives.
- **Do** end every alert row with an action button or a done chip; the top alert's ₹ figure is the only one set in Chili.
- **Do** divide rows inside a panel with 1px #E1E9E4 hairlines and keep panels as the only shadowed surface.
- **Do** label sample data with the solid turmeric badge everywhere synthetic data appears.
- **Do** animate data changes through the leak counter (recount, FLIP reorder, green or chili wash flash) and honor prefers-reduced-motion.
- **Do** use stroke icons (20px, 2px stroke, round caps) from the inline sprite, inheriting currentColor.

### Don't:
- **Don't** use Chili for anything that is not money lost or at risk, the alert count, or the action that stops a loss.
- **Don't** use solid turmeric for warnings; warnings use the turmeric wash and ink.
- **Don't** build a grid of same-size KPI tiles over a chart; figure rows are hairline-divided columns with one figure leading.
- **Don't** nest cards inside panels or add shadows to rows, chips or buttons.
- **Don't** introduce a second typeface for display; Figtree at 800 is the display voice.
- **Don't** use em dashes anywhere in interface copy or documentation.
- **Don't** imitate real marketplace sites in mock portals; they are labelled MOCK.
