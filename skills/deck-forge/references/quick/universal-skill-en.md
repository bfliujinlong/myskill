# Client-Facing PowerPoint Deck Production — Universal Skill

> A reusable, tool-agnostic procedure for producing client-facing PowerPoint
> decks (CISO review, value review, quarterly review, presales proposal).
> Paste this into any LLM system prompt, agent config, or repository README.

---

## Scope and Constraints

**Permitted tools (exhaustive list):**

- `python-pptx` — PPTX generation and manipulation
- `Pillow` — image creation, resizing, format conversion
- `LibreOffice soffice` — headless PPTX → PDF conversion
- `pdftoppm` (poppler-utils) — PDF → PNG rasterisation

**Absolute prohibitions:**

| Prohibition | Applies to |
|---|---|
| Never delete text merely to make it fit on a slide | All steps |
| Never invent numbers, people, company names, or case studies | All steps |
| Never use blue as the accent colour | All visual output |
| Never use gradient fills, glow, 3-D effects, or emoji decoration | All visual output |
| Always separate build-for-learning from build-for-keeping | All artifacts |
| Treat verification, not generation, as the bottleneck | Time allocation: 30% gen / 70% verify |

---

## Roles and Permissions

| Role | Responsibilities | Permissions |
|---|---|---|
| **Requestor** | Provides briefing, data sources, brand guide; resolves "[ASSUMPTION]" and "[DATA NEEDED]" tags; gives final sign-off | Read all artifacts; approve/reject at QA gate |
| **Producer** (you / the agent) | Executes Steps 1–8; generates all build-for-learning and build-for-keeping artifacts; runs all validation checks | Create, read, modify all working artifacts; must NOT deliver build-for-learning artifacts to Requestor |
| **Reviewer** (optional) | Independently verifies QA checklist; checks data provenance chains; performs tone review | Read all artifacts including source data; can file FAIL verdicts that block delivery |
| **Recipient** (client) | Receives ONLY the final delivery package (PPTX + PDF + HTML) | Read final delivery artifacts only; never sees drafts, storylines, repair logs, or QA reports |

**Escalation rules:**

- Producer cannot override a Reviewer FAIL verdict; must fix and re-submit.
- If Requestor is unresponsive for > 24 hours on a blocking "[ASSUMPTION]" tag, Producer may proceed with the assumption clearly marked in speaker notes, but the QA gate FAIL for unresolved assumptions remains active.
- No role may approve their own work at the QA gate. If working solo, the QA checklist must be executed as a distinct pass with a fresh reading of every slide, not from memory.

---

## Workflow

Content overflows the slide bounding box │ ├─ 1. Can the slide be split into two slides? │ YES → Split. First slide: main conclusion + key evidence. │ Second slide: supporting detail + remaining evidence. │ Both retain the same section header in speaker notes. │ NO ↓ │ ├─ 2. Can supporting detail move to an appendix slide? │ YES → Move detail to a numbered appendix slide (e.g., "Appendix A-3"). │ Add cross-reference on the content slide: "Detail in Appendix A-3." │ NO ↓ │ ├─ 3. Can body text be restructured as a compact table? │ YES → Convert bullets to a 2–3 column table. │ Body font may be reduced to 14 pt (never below). │ NO ↓ │ ├─ 4. Can body font be reduced to 14 pt? │ YES → Reduce body font to 14 pt. 14 pt is the absolute floor. │ NO ↓ │ └─ 5. ESCALATE to Requestor. Present the content and ask which information to move to a companion document or handout.

*** NEVER delete text to make it fit. *** *** NEVER reduce font below 14 pt body / 10 pt footnote. ***


---

## Common Failures

| Failure | Root Cause | Resolution |
|---|---|---|
| Text overflows bounding box | Body text too long for layout | Overflow decision tree: split → appendix → table → font reduction (never delete) |
| Numbers do not match source | Copy-paste error or stale data | Re-pull from source, diff against slide, correct |
| Slide title is a topic label | Author wrote "Security Posture" not a conclusion | Rewrite as declarative: "Security posture improved 40% after migration" |
| AI tone in final output | Superficial de-AI pass | Re-run banned-word scan; rewrite with concrete, specific language |
| Blue accent appears | Template default or brand override | Replace `RGBColor` values in python-pptx; re-rasterise to confirm |
| PDF conversion corrupts chart | LibreOffice rendering bug | Render chart as PNG via Pillow; insert as image; re-export |
| HTML file too large | High-res PNGs | Reduce DPI to 120; re-encode Base64 |
| Gradient/glow/3-D in template | Inherited from source .pptx | Strip XML elements: `<a:gradFill>`, `<a:outerShdw>`, `<a:sp3d>` via python-pptx |

---

## References

- python-pptx: https://python-pptx.readthedocs.io/
- Pillow: https://pillow.readthedocs.io/
- LibreOffice CLI: https://wiki.documentfoundation.org/UserProfile
- pdftoppm: poppler-utils man page
