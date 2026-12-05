---
name: "Career Bhaiya"
description: "Learn. Build. Become."
colors:
  terracotta: "#dc7957"
  terracotta-hover: "#cf6846"
  paper: "#f8f7f3"
  surface: "#ffffff"
  ink: "#171717"
  muted: "#646158"
  rule: "#e2ddd2"
  rail: "#232422"
  dark-paper: "#191918"
  dark-surface: "#232321"
  dark-ink: "#f4f0e8"
  dark-accent: "#ed9978"
typography:
  display:
    fontFamily: "Source Serif 4, Georgia, Times New Roman, serif"
    fontSize: "clamp(2.6rem, 4.2vw, 4.2rem)"
    fontWeight: 500
    lineHeight: 0.99
    letterSpacing: "-0.055em"
  headline:
    fontFamily: "Source Serif 4, Georgia, Times New Roman, serif"
    fontSize: "clamp(2.1rem, 3.6vw, 3.4rem)"
    fontWeight: 500
    letterSpacing: "-0.035em"
  body:
    fontFamily: "DM Sans, Segoe UI, system-ui, -apple-system, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.9375rem"
  code:
    fontFamily: "IBM Plex Mono, ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
rounded:
  small: "5px"
  control: "8px"
  panel: "14px"
spacing:
  small: "0.5rem"
  control: "1rem"
  section: "2rem"
components:
  button-primary:
    backgroundColor: "{colors.terracotta}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "0 1rem"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
  button-quiet:
    rounded: "{rounded.control}"
  sidebar-link:
    padding: "11px 10px"
  selected-filter:
    height: "36px"
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
  guide-panel:
    rounded: "{rounded.control}"
---

# Career Bhaiya design system

## Overview

**Midnight Editorial**

A charcoal navigation rail frames a warm reading surface. The overview pairs a photographic mountain ridge with a short invitation to choose the next step. Inside the workspace, type, horizontal rules, and task controls carry the hierarchy.

- Serif headings and compact sans-serif controls
- A warm terracotta accent and a dark navigation rail
- Flat surfaces with fine borders

## Colors

Terracotta draws attention to primary actions. The charcoal rail retains its own palette across both themes. Ink marks the active filter on the light canvas. Success and error controls pair semantic color with text or an icon.

## Typography

**Type roles.** Use the serif for editorial headings and DM Sans for instructions, forms, and navigation. The oversized cover title is specific to the overview. Career names and guide titles use a smaller serif setting. Code and structured predictor output use the monospace family.

## Layout

**Reading order.** Place the current task and its progress above controls for creating additional work. The shell reserves 232px for expanded navigation and 72px when collapsed. The content area caps at 1320px. On phones, the bottom navigation and menu provide access to all eight destinations. The resource grid adapts to the available width.

## Elevation & Depth

A fine border separates working panels from the canvas. Popovers and dialogs can use the floating shadow to clarify where keyboard focus has moved. Routine content panels sit flat.

## Shapes

Controls and panels share modest corner radii. Circular treatments identify the profile shortcut and the sun in the cover composition. The guide panel has a heavier top rule.

## Components

The warm primary button commits a task. An outlined secondary button supports an adjacent action. Quiet buttons sit within rows where the surrounding content supplies context. Selected filters invert the text and background. The roadmap shows each completed milestone with a checkbox alongside its title.

## Do's and Don'ts

- Give every task a visible next action.
- Keep cover copy clear of the mountain ridge at narrow widths.
- Avoid repeating the route name above its heading.
- Avoid showing progress before the underlying task reports it.
