# Source files

- `PROMPT.md`: the original brief (Part B still to do)
- `call-prep.md`, `demo-script.md`, `cost-optimisation.md`: text behind the three PDFs
- `demo-spec.md`: the build spec the demo was built from (section 11 lists what was added after). The demo now runs as a web app (`lickles-demo/server.py`); the Streamlit screens the spec describes are kept as the fallback.
- `build/pdfs.py`: `python3 build/pdfs.py` rebuilds all three PDFs (needs Google Chrome)
- `build/deck.js`: rebuilds the deck; needs pptxgenjs (`npm install pptxgenjs` in any folder, then
  `NODE_PATH=<that folder>/node_modules node build/deck.js ../Lickles_Pilot_Deck.pptx <pptx skill>/scripts/apply_theme.js`)
- Slide 7 (system architecture) also reads `build/slide7_notes.js` (its speaker notes) and `build/aws-icons/`
  (official AWS Architecture Icons, release 31 Jul 2026, unaltered: the SVG from the package and a PNG made from it).
- `build/today.png`: the app screenshot on slide 4. If the app's look or numbers change, start the app
  (`python3 server.py` in `lickles-demo`), run `python3 build/screenshot.py`, then rebuild the deck. The script runs a fetch
  to get the after-fetch screen and resets the demo when it's done.
