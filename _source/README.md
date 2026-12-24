# Source files

The text and scripts behind everything in `call/`, `for-client/` and `reference/`.

| Source | Becomes |
|---|---|
| `call-prep.md` | `call/Lickles_Call_Prep.pdf` |
| `deck-script.md` | `call/Lickles_Deck_Script.pdf` |
| `demo-script.md` | `call/Lickles_Demo_Script.pdf` |
| `pilot-note.md` | `for-client/Lickles_Pilot_Note_DRAFT.pdf` (fill in the blanks after the call, rebuild, drop `_DRAFT`) |
| `cost-optimisation.md` | `reference/Lickles_Cost_Optimisation_Research.pdf` |
| `build/deck.js`, `build/architecture_notes.js` | `call/Lickles_Proposal_Deck.pptx` (slides 1 to 10 for the call, the demo last; 11 to 17 an appendix redrawn from `docs/adr/`) |

Not rendered: `PROMPT.md` (the original brief), `build-plan.md` (Part B, the plan after the call; its pilot sections still describe the old Google Sheet plan) and `demo-spec.md` (the build spec the demo came from; section 12 describes the current web app).

The Business BRD (`for-client/Lickles_Business_BRD.docx`) has no source here. Edit the .docx itself.

## Rebuild

- **PDFs:** `python3 build/pdfs.py` rebuilds all five (needs Google Chrome and `pip install markdown`). Page 1 of the call prep and the whole pilot note must each fit on one page; check after any edit.
- **Deck:** needs pptxgenjs (`npm install pptxgenjs` in any folder), then
  `NODE_PATH=<that folder>/node_modules node build/deck.js ../call/Lickles_Proposal_Deck.pptx <pptx skill>/scripts/apply_theme.js`.
  Slide 12 (architecture) reads `build/architecture_notes.js` (its speaker notes) and `build/aws-icons/` (official AWS Architecture Icons, release 31 Jul 2026, unaltered: the SVG from the package and a PNG made from it).
- **Slide 4 screenshot:** `build/today.png`. If the app's look or numbers change, start the app (`python3 server.py` in `lickles-demo`), run `python3 build/screenshot.py`, then rebuild the deck. The script runs a fetch to get the after-fetch screen and resets the demo when it's done.
