---
name: client-facing-deck-production
description: "Use when producing client-facing PowerPoint decks"
---

# Client-Facing PowerPoint Deck Production

## Overview

A reusable, tool-agnostic procedure for producing client-facing PowerPoint decks—CISO review, value review, quarterly review, presales proposal—using only `python-pptx`, `Pillow`, `LibreOffice soffice`, and `pdftoppm`. No proprietary tools, no MCP, no cloud services, no vendor-specific CLI.

This skill enforces a **verification-first** philosophy: generation is cheap; catching errors, overflow, hallucinated data, and AI-sounding prose is the actual bottleneck. Every step therefore contains an explicit **Validate** gate that must pass before proceeding.

**Absolute prohibitions (apply to every step):**

- Never delete text merely to make it fit on a slide.
- Never invent numbers, people, company names, or case studies.
- Never use blue as the accent colour.
- Never use gradient fills, glow effects, 3-D effects, or emoji as decoration.
- Always separate "build-for-learning" (drafts, explorations) from "build-for-keeping" (the final artifact handed to the client).

## When to use

- A client or internal stakeholder has requested a PowerPoint deck (CISO review, value review, quarterly business review, presales proposal, or similar).
- The deliverable must be visually polished, factually verified, and free of AI-generated tone.
- The operating environment is constrained to open-source / OSS-compatible tooling only.

## Workflow

### Step 1 — Baseline Capture

| Field | Detail |
|---|---|
| **Input** | (a) Existing deck or slide screenshots if available; (b) Brand guide / colour palette / logo files; (c) Raw data sources (spreadsheets, reports, prior decks); (d) Stakeholder name, title, company. |
| **Output** | A `baseline.md` file containing: brand hex codes (primary, secondary, accent—accent must NOT be blue), font family names, logo path, slide dimensions (default 13.333 × 7.5 in), and an inventory of every reusable asset. |
| **Validate** | Confirm accent colour is not any shade of blue (#0000FF–#0066FF range or named "blue"). Confirm no gradient, glow, 3-D, or emoji tokens appear in any reusable asset. If the source brand guide mandates blue, escalate to the requestor and ask for an alternative accent. |
| **On failure** | If no brand guide exists, create a minimal `baseline.md` with: primary = #1A1A1A (charcoal), secondary = #FFFFFF, accent = #D94F00 (burnt orange), font = Calibri. Log that defaults were applied. |

### Step 2 — Requirements Framing

| Field | Detail |
|---|---|
| **Input** | Requestor briefing (email, voice notes, chat transcript), audience profile, meeting date, allotted presentation time. |
| **Output** | A `requirements.md` file containing: (1) Deck type (CISO review / value review / QBR / presales proposal); (2) Audience and their top three concerns; (3) Mandatory sections; (4) Hard page-count ceiling (compute: presentation minutes ÷ 2 = max content slides, +1 title, +1 closing, + appendix); (5) Data provenance list—every number must trace to a named source file and cell/row; (6) Success sentence: "After this deck, the audience will ___." |
| **Validate** | Requirements doc must contain all six items. Any item marked "TBD" blocks the workflow; return to requestor. |
| **On failure** | If the requestor is unavailable, draft the requirements with explicit "[ASSUMPTION]" tags on every uncertain item. These tags must be resolved before Step 4. |

### Step 3 — Storyline (One Conclusion per Slide)

### Step 4 - Production

| Field | Detail |
|---|---|
| **Input** | `storyline.md`, `baseline.md`, template `.pptx` (or `none`), logo and image paths. |
| **Output** | `draft_v1.pptx` plus the build script `build_deck.py`. |
| **Validate** | Every slide uses a layout that exists in the template; rasterise all pages and inspect them; zero blue accent pixels; every run uses the brand font; title >= 24 pt, body >= 16 pt, footnote >= 10 pt. |
| **On failure** | No suitable layout in the template -> draw the slide inside a Title Only layout with shapes. Never create a new master. Native charts that render blank in previews -> draw the chart with shapes, or embed a PNG made with Pillow. |

### Step 5 - Typography and layout repair

| Field | Detail |
|---|---|
| **Input** | `draft_v1.pptx`, rasterised PNGs of every page, `baseline.md`. |
| **Output** | `draft_v2.pptx` plus `repair_log.md` (one row per defect: slide, defect, resolution). |
| **Validate** | Text content identical to `draft_v1` (diff every text frame; only column headers may be added); minimum font sizes respected; margins >= 0.4 in on all four edges; no text overlapping an adjacent shape on the re-rendered pages. |
| **On failure** | Content does not fit -> follow the overflow decision tree in Guardrails. Never delete text, never go below the font floor. |

Repair order matters: font substitution changes text width first, so substitute the brand font **before** measuring. Then reflow, then set one font size per group (largest size that fits), then widen text boxes to the container edge, then unify margins. Rewriting a file with python-pptx loses the slide background in some templates; when the deck must keep its original background, rewrite the PPTX as a zip of XML strings instead of re-saving it.

### Step 6 - De-AI-tone rewrite

| Field | Detail |
|---|---|
| **Input** | `draft_v2.pptx` (all slide text and speaker notes). |
| **Output** | Before/after table per slide, then `draft_v3.pptx` plus `detone_deck.py`. |
| **Validate** | Banned-word scan returns zero hits, or each retained term carries a `[TERM RETAINED: reason]` note; numbers, names, dates and source references unchanged; both language versions changed in the same place. |
| **On failure** | New wording does not fit -> shorten the wording. Do not reduce the font size below the floor. |

Prefer concrete operational verbs over abstractions, write titles as "what was done, what it delivered", and split long noun chains joined by "and" into short clauses with semicolons. Keep the author's original meaning; do not rewrite from scratch.

### Step 7 - QA gate

| Field | Detail |
|---|---|
| **Input** | `draft_v3.pptx`, `draft_v1.pptx` as baseline, `requirements.md`, `baseline.md`. |
| **Output** | `qa_report.md` filled in, every item marked PASS or WARN with a reason. |
| **Validate** | Deterministic checks run in this fixed order: text diff vs baseline -> font census -> blue/gradient/glow/3D scan in the XML -> full render of every page -> data and terminology cross-check against sources. |
| **On failure** | Any FAIL sends the deck back to the step that owns it (5 for layout, 6 for wording, 4 for structure), then the whole gate re-runs from the top. |

The gate is executed as a separate pass with a fresh read of every page, not from memory. If you are working solo, you are still not allowed to approve your own work without that pass.

### Step 8 - Delivery and HTML export

| Field | Detail |
|---|---|
| **Input** | The deck that passed the QA gate, `baseline.md` (title, language), delivery directory. |
| **Output** | `<Client>_<Topic>_<LANG>_<date>v<N>.pptx` (new version every round, never overwrite), a PDF next to it, an optional single-file HTML, and a short delivery message. |
| **Validate** | File size on disk equals the size of the working copy; PDF page count equals slide count; the HTML opens offline and its visible text matches the PPTX page by page. |
| **On failure** | Write to the delivery folder refused because the file is open in PowerPoint -> save under a new name and say so. Delivery target unreachable -> hand over a download link and state plainly that the file is not on their machine yet. |

HTML export: render the PDF to PNG with `pdftoppm` at 150 DPI, Base64-encode each page, and emit one self-contained file with CSS-only navigation. If the result exceeds 25 MB, re-render at 120 DPI.

## Guardrails

| Rule | Why |
|---|---|
| Never delete text to make it fit | Deleting content is an unreviewable change that silently drops a commitment or a number. Split, move to an appendix, convert to a table, or escalate instead. |
| Never invent numbers, people, companies or case studies | A deck handed to a client is a public claim. Unverified content is worse than missing content. |
| Never use blue as the accent colour | House rule. Use a dark red or a deep green accent. |
| No gradient, glow, 3-D or emoji decoration | These read as generated rather than authored, and they do not carry information. |
| Never overwrite an existing version | The client or the author may have edited the file in place; the previous version is the only rollback. |
| Keep internal effort and cost out of external versions | Internal day rates and staffing are not client-facing facts. |

### Overflow decision tree (when content will not fit)

```
Content overflows its box
|- 1. Can the slide be split into two slides?
|     YES -> split: page A = conclusion + key evidence, page B = supporting detail
|- 2. Can the detail move to a numbered appendix slide?
|     YES -> move it, add "Detail in Appendix A-3" on the content slide
|- 3. Can the bullets become a compact 2-3 column table?
|     YES -> convert, body may drop to 14 pt
|- 4. Can the body drop to the font floor (14 pt body / 10 pt footnote)?
|     YES -> drop it, one size for the whole group
|- 5. Escalate to the requestor
      -> show the content, ask what to cut or move to a handout
NEVER delete text. NEVER go below the floor.
```

## Quality gates

Run in this order; each is a hard stop.

| # | Gate | Pass condition |
|---|---|---|
| 1 | Baseline captured | Working copy and baseline copy exist, same page count, brand card loaded |
| 2 | Requirements framed | Six fields filled, no `TBD`, page ceiling computed |
| 3 | Storyline | One declarative conclusion per slide, every number has a source reference |
| 4 | Build | Only template layouts used, renders clean, fonts and sizes within limits |
| 5 | Layout repair | Text diff vs draft_v1 empty, margins and font floors respected |
| 6 | Tone | Banned-word scan clean or annotated, numbers untouched |
| 7 | Programme check | No blue, no gradient/glow/3-D/emoji, all files open |
| 8 | Delivery | Versioned filename, PDF page count matches, HTML text matches |

Keep one tracked signal per gate: revert rate for verification, time from evidence to decision, and the share of failed experiments actually killed on schedule. Add capability only as fast as the checks keep up.

## Common failures

| Symptom | Cause | Fix |
|---|---|---|
| Text overflows the box | Body text too long for the layout | Overflow decision tree; never delete text |
| File grows from 2 MB to 20 MB+ | PowerPoint embedded the CJK font | Strip unused embedded fonts from the package |
| A 0.5 pt divider does not render | Renderers drop hairline rules | Use 0.75 pt |
| Cover page turns white after re-save | Re-saving with python-pptx dropped the `<p:bg>` fill | Rewrite the PPTX as zip XML strings instead of re-saving |
| Brand font measures the same as a non-existent font | The renderer did not load the brand font | Calibrate with a file that has the font embedded; otherwise add 5% slack and tell the user to confirm in PowerPoint |
| Native charts are blank in preview or mobile | The preview does not render chart parts | Draw the chart with shapes |
| Numbers on the slide differ from the source | Copy-paste error or stale data | Re-pull from the source, diff, correct |
| Slide title is a topic label | Author wrote the section name | Rewrite as a conclusion sentence |

## References

- `python-pptx` - https://python-pptx.readthedocs.io/
- `Pillow` - https://pillow.readthedocs.io/
- LibreOffice headless conversion - https://wiki.documentfoundation.org/UserProfile
- `pdftoppm` (poppler-utils) man page
- Brand cards and word-width tables live next to this file in `templates/brands/`; the six-stage prompt library is `references/quick/prompt-library-en.md`.
