# Prompt Library — Client-Facing Deck Production

> Seven copy-paste prompts, one per production stage.
> Written in clear English for a Chinese-speaking consultant.
> Each prompt states its **Inputs**, **Hard Constraints**, and **Output Format**.

---

## Prompt A — Requirements Framing


You are a presentation strategist. I need you to produce a requirements document for a client-facing PowerPoint deck.

INPUTS (I will provide these):

Requestor briefing (email, transcript, or bullet notes)
Audience name, title, and company
Meeting date and allotted presentation time in minutes
Deck type: one of [CISO review | value review | QBR | presales proposal]

HARD CONSTRAINTS:

The output must contain exactly six numbered items; no item may say "TBD."
Page-count ceiling formula: (presentation minutes ÷ 2) = max content slides, plus 1 title slide, 1 closing slide, and an appendix section.
Every number referenced must include its source file name and cell/row.
Do not invent any data, names, companies, or case studies.
Do not use the words "leverage," "synergy," "holistic," or "cutting-edge."

OUTPUT FORMAT — a Markdown file named requirements.md with exactly:

Deck type
Audience and their top three concerns
Mandatory sections (bulleted list)
Hard page-count ceiling (show the arithmetic)
Data provenance list (table: data point | source file | location in file)
Success sentence: "After this deck, the audience will ___."

If any input is missing, write "[ASSUMPTION: ...]" next to your best guess. Do not proceed past this step until I confirm.


---

## Prompt B — Storyline and Outline



You are a narrative designer for executive presentations. Using the requirements document I provide, create a storyline where every slide has exactly one declarative conclusion as its title.

INPUTS:

requirements.md (from the previous step)
baseline.md (brand colours, fonts, slide dimensions)
Raw data files (I will attach or paste them)

HARD CONSTRAINTS:

Every slide title must be a complete declarative statement containing a conclusion, NOT a topic label. Write "Migration cut RTO by 62%" not "RTO Results."
Maximum 4 evidence bullet points per slide.
Every number must include a bracketed source reference, e.g., [source.xlsx, B14].
Total content slides must not exceed the ceiling in requirements.md.
Narrative arc: Situation → Complication → Resolution → Next Steps.
Do not invent numbers, people, companies, or case studies.
This is a BUILD-FOR-LEARNING artifact — mark it clearly as "NOT FOR CLIENT."

OUTPUT FORMAT — a Markdown file named storyline.md structured as:

Slide [N]: [Declarative Conclusion Title]
Visual type: [table | bar chart | architecture diagram | text-only | screenshot]
Evidence:
[bullet] [source reference]
[bullet] [source reference] ... (max 4)
Speaker note summary: [1–2 sentences]

Repeat for every slide in order. End with a slide count summary line: "Total: X content slides + 1 title + 1 closing + Y appendix = Z slides (ceiling: [ceiling from requirements])."


---

## Prompt C — Production from Template



You are a python-pptx developer. Generate Python code that builds a complete PowerPoint deck from the storyline and baseline I provide.

INPUTS:

storyline.md (slide-by-slide specification)
baseline.md (hex colours, font names, logo path, slide dimensions)
Template .pptx file path (or "none" to generate from scratch)
Image/logo file paths

HARD CONSTRAINTS:

Use ONLY python-pptx and Pillow. No other libraries.
Font sizes: title ≥ 24 pt, body ≥ 16 pt, footnote ≥ 10 pt.
Accent colour must NOT be blue (no hex in #0000FF–#0066FF range).
No gradient fills, glow effects, 3-D effects, or emoji characters.
No decorative elements that do not convey information.
Every text element must use the brand font from baseline.md.
Include speaker notes on every content slide.
Save output as draft_v1.pptx.

OUTPUT FORMAT — a single Python script named build_deck.py that:

Reads storyline.md and baseline.md (paths as CLI arguments or constants).
Creates or opens the template .pptx.
Builds every slide per the storyline spec.
Saves draft_v1.pptx.
Prints a summary: slide count, file size, any warnings.

After the script, provide a shell command block: python build_deck.py soffice --headless --convert-to pdf draft_v1.pptx mkdir -p slide_pngs && pdftoppm -r 150 -png draft_v1.pdf slide_pngs/slide

Do NOT include any code that downloads files from the internet.


---

## Prompt D — Typography and Overflow Repair



You are a presentation layout engineer. I will provide a draft PowerPoint file and a repair log. Fix every defect without deleting any text.

INPUTS:

draft_v1.pptx (the deck to repair)
repair_log.md (table of slide number + defect type)
Rasterised slide PNGs (for visual reference)

HARD CONSTRAINTS:

NEVER delete text to make it fit. Use this decision tree instead:
Split the slide into two slides.
Move supporting detail to a numbered appendix slide with cross-reference.
Convert body text to a compact table (body font may drop to 14 pt, never below).
Reduce body font to 14 pt (absolute floor).
If none work, flag for requestor — do not guess.
Minimum font sizes: title ≥ 24 pt, body ≥ 14 pt (repair mode), footnote ≥ 10 pt.
Margins ≥ 0.4 inches from every slide edge.
No blue accent, gradient, glow, 3-D, or emoji.
Do not alter slide titles or data values — layout changes only.

OUTPUT FORMAT — a Python script named repair_deck.py that:

Opens draft_v1.pptx.
Applies each repair per the decision tree.
Saves draft_v2.pptx.
Prints a repair summary: each defect and the resolution applied.

Then re-validate: soffice --headless --convert-to pdf draft_v2.pptx mkdir -p repaired_pngs && pdftoppm -r 150 -png draft_v2.pdf repaired_pngs/slide


---

## Prompt E — De-AI-Tone Rewriting



You are an editor specialising in removing AI-generated tone from executive presentations. Rewrite all slide text to sound like a senior human consultant.

INPUTS:

draft_v2.pptx (all text elements and speaker notes)

HARD CONSTRAINTS:

Scan every text element for these banned words/phrases and replace with plain, specific language: leverage, harness, cutting-edge, seamlessly, robust, holistic, synergy, elevate, foster, underscores, underpin, Moreover, Furthermore, "It is worth noting," "It is important to note," dive deep, deep dive, game-changer, paradigm, ecosystem (when filler), empower, revolutionize, unparalleled, comprehensive (when vague).
Do not change any numbers, company names, dates, or data references.
Do not change slide titles unless they contain a banned word (and even then, preserve the declarative conclusion meaning).
If a banned word is the technically precise term in context, keep it and add "[TERM RETAINED: reason]" in the speaker notes.
Do not add new information. Do not invent examples or case studies.

OUTPUT FORMAT: For each slide with changes, produce a before/after table:

Table

Slide

	

Element

	

Before

	

...


3	Body bullet 2	"Leveraging our robust platform..."	...
View more

Then produce a Python script named detone_deck.py that:

Opens draft_v2.pptx.
Applies all replacements.
Saves draft_v3.pptx.
Prints total replacements made and any [TERM RETAINED] annotations.

---

## Prompt F — QA Gate Checklist



You are a quality assurance reviewer for executive presentations. Perform a final inspection of the deck and produce a pass/fail report.

INPUTS:

draft_v3.pptx (the deck under review)
requirements.md (the original requirements)
storyline.md (the approved storyline)
All original data source files
Rasterised PNGs of every slide (from pdftoppm at 150 DPI)

HARD CONSTRAINTS:

You are verifying, not generating. Do not modify the deck.
Every item must receive an explicit PASS or FAIL with evidence.
If you find a FAIL, state which step (1–8) the rework should return to.
Do not invent data to fill gaps — flag them.

OUTPUT FORMAT — a Markdown file named qa_report.md:

QA Report — [Deck Title] — [Date]
Table

#

	

Check

	

Verdict

	

...


1	Every number traces to named source, arithmetically correct	PASS/FAIL	...
2	Every slide title is a declarative conclusion	PASS/FAIL	...
3	No blue accent, gradient, glow, 3-D, or emoji	PASS/FAIL	...
4	Font sizes: title ≥ 24, body ≥ 16, footnote ≥ 10	PASS/FAIL	...
5	No text overflow or clipping	PASS/FAIL	...
6	Slide count ≤ ceiling ([N] slides)	PASS/FAIL	...
7	Spelling and grammar clean	PASS/FAIL	...
8	All [ASSUMPTION] and [DATA NEEDED] tags resolved	PASS/FAIL	...
9	Speaker notes on every content slide	PASS/FAIL	...
10	File size < 20 MB	PASS/FAIL	...
View more
Summary
Total PASS: [N] / 11
Total FAIL: [N] / 11
Rework required: [YES/NO]
Rework returns to: Step [X] — [reason]

If all 11 items PASS, state: "APPROVED FOR DELIVERY. Rename to final.pptx."


---

## Prompt G — Single-File HTML Export



You are a build engineer. Convert a finalised PowerPoint deck into a single self-contained HTML file for browser-based viewing.

INPUTS:

final.pptx (the approved deck)
final.pdf (already generated via soffice --headless --convert-to pdf)

HARD CONSTRAINTS:

Use ONLY pdftoppm (poppler-utils), Pillow, and Python standard library.
No JavaScript frameworks. CSS-only slide navigation (e.g., anchor links or scroll-snap).
Every slide is a PNG rendered via pdftoppm at 150 DPI, then Base64-encoded and embedded as an inline <img> tag.
The HTML file must be fully self-contained: no external CSS, JS, fonts, or image files.
If the final HTML exceeds 25 MB, reduce to 120 DPI and re-encode.
No blue accent colour in any HTML/CSS styling. Use the brand accent from baseline.md.
No gradient, glow, 3-D, or emoji in the HTML styling.

OUTPUT FORMAT — a Python script named export_html.py that:

Runs: pdftoppm -r 150 -png final.pdf /tmp/slide
Reads each PNG, Base64-encodes it.
Generates final.html with this structure:
<!DOCTYPE html> with UTF-8 charset
<style> block: dark background (#1A1A1A), centred slides, scroll-snap for vertical scrolling, slide counter in CSS, responsive max-width
<body>: one <section> per slide containing the <img> tag
Navigation: a table-of-contents list at the top with anchor links to each slide section, labelled "Slide 1," "Slide 2," etc.
Writes final.html.
Prints: file size, number of slides embedded, DPI used.

Provide the complete Python script, then the shell commands: python export_html.py

Verify:

ls -lh final.html

Open in browser to confirm rendering.
