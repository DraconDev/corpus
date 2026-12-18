# Corpus UI audit

18 December 2026

Scope: the workspace served by the Rust launcher at `http://127.0.0.1:8788` (a separate instance built from the current tree, empty scan database), reviewed at 1920×831 and 390×844, with DOM, accessibility, contrast and layout measurements. Provider branding cleanup landed in the same pass and is verified below.

## Verified in this pass

- **Provider branding no longer leads the product.** The sidebar footer now reads `Whole-corpus audit` with an `AI ready` pill instead of `SubQ Savant` / `Configured` (`src/server.rs`, `src/corpus/app.py`). Hover title keeps the actionable key state. Ask, plan and audit copy say "the provider" instead of naming the vendor (`src/corpus/workspace.html`). README no longer pitches context-window size against competitors and describes the single-pass guarantee instead.
- **Collapsed Samples no longer leaves invisible focusable controls.** With the disclosure closed the four sample buttons were `display:flex`, laid out under the sidebar footer, unreachable by pointer but still in the keyboard tab order (42 tabbable controls; hit-testing the first button returned the footer element). `#sources{display:grid}` won on ID specificity over the earlier attempt to hide a direct-child `nav`. Fixed with `aside .sidebar-more:not([open]) #sources{display:none}` (`src/corpus/workspace.html:201`); tabbable controls drop to 38 and opening the group still lists all four samples.
- Contrast of muted body text measures 10.8:1 against the surface colour, and every visible control has an accessible name or a visible label. `:focus-visible` outlines exist, so the absence of an outline after programmatic focus is not a defect.

## Findings

### P1 · The first screen still has no single next action

The prompt is the product, but "Quick scan" sits in the page header with equal weight, the sidebar repeats it as a nav item, and "Connected sources" is the largest block on the page. A newcomer has to read four systems before acting.

**Impact** — the demo path is not the obvious first move; duplicate quick-scan entry points dilute the prompt.

**Fix** — one action row (`Try the demo`, `Create project`, `Connect a source`), prompt focused by default, connected sources collapsed on first run.

### P1 · Internal fixtures are exposed as navigation peers

Samples exposes `Settlement audit`, `Atlas work graph`, `Atlas knowledge` and `Demo files` beside real projects. Three are engineering corpora; one duplicates the prompt target selector, which already defaults to `Demo files`.

**Impact** — users cannot tell which sample is the intended starting point, and the largest fixture invites an expensive first scan.

**Fix** — keep one `Try the demo` entry in the default surface, move the others behind an operator group, and stop using the same label for the prompt target and the sample.

### P2 · Local folder chips list repository internals

`Local folders` renders chips for `corpus`, `demo`, `generated`, `scripts`, `src`, `tests` — the project's own top-level directories, including generated stress fixtures.

**Impact** — development paths read as product sources and add noise to a card that is already the tallest element.

**Fix** — show the workspace root plus recently used folders; put raw directory browsing behind `Browse folders`.

### P2 · GitHub chip scroller clips a row mid-height

The repo chip area is a fixed-height scroll region whose last visible row is cut in half at both widths, and no scrollbar is visible until hover, so the cut row reads as a rendering bug rather than "more below".

**Impact** — the card looks broken and the scroll affordance is undiscoverable.

**Fix** — size the region to a whole number of rows, or add a bottom fade plus `+N more` control as the terminal affordance.

### P3 · Empty states are inconsistent

`Projects` has a title, helper sentence and action; `Recent scans` shows only `No saved scans yet.` with no next step.

**Fix** — give both the same shape: what this is, why it is empty, one action.

### P3 · Mobile nav loses its section label

At 390 px the sidebar becomes a horizontal rail; `No projects yet` renders as an unlabelled item directly under the nav tabs because the `Projects` eyebrow is not visible there.

**Fix** — keep the eyebrow, or render the empty state inside the content area rather than the nav.

## Screenshots

- Desktop, cleaned copy and collapsed samples: `chrome-9d95e65b`, `chrome-95b2892c` (expanded).
- Mobile 390 px: `chrome-0ca6d9d6`.

## Gates

- `cargo test --locked --offline` — all suites pass.
- `.venv/bin/python -m pytest -q` — 48 passed.
- `cargo fmt --all -- --check`, `git diff --check` — clean.
- Interaction checks were run against a throwaway instance on port 8788 with a temporary scan database; the running workspace instance was not touched.
