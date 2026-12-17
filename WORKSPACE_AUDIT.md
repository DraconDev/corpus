# Corpus workspace audit and task list

17 December 2026

## Scope

This audit covers the Rust workspace served at `http://127.0.0.1:8787`, with attention to the first screen, the Samples navigation and the demo path. The unified prompt and existing connection behavior remain in scope as regression constraints.

## Current findings

### P0 · First screen is overloaded

The default view presents the prompt, three suggested prompts, a disclosure, connected sources, projects, recent scans, a quick scan button and a full navigation rail. The page is technically responsive, but the user has to decide what to do before seeing a clear first-run path.

**Impact**

- Demo content competes with real work.
- The first useful action is not visually dominant.
- The same source concepts appear in the sidebar, prompt selector and connected-sources card.

### P0 · Samples are internal fixtures exposed as product navigation

The Samples group can contain Settlement audit, Atlas work graph, Atlas knowledge and Demo files. The first three are valuable test corpora, but they read like production workspaces. Atlas work graph is a stress corpus and Settlement audit has a specialized purpose. They should not be peers of a normal user project.

**Impact**

- The sidebar grows as generated folders appear.
- Users cannot tell which sample is the recommended starting point.
- Large fixtures invite an expensive or slow first scan.

### P1 · Demo files are too weak as a product demonstration

The checked-in `demo/` folder contains only the application fixture files. It does not tell a short story through a deliberately selected set of documents with an obvious question and an expected result.

**Impact**

- “Demo files” does not highlight the value of citations, contradictions or project creation.
- The user must invent a prompt and understand the source picker before seeing a meaningful result.

### P1 · Savant status is implementation language

The sidebar currently displays “SubQ Savant” and a status pill such as “Configured”. That is useful for operators, but it does not explain what the user can do or whether a scan will use a live provider or offline demo mode.

**Impact**

- “Configured” sounds like a setup state rather than a capability.
- Provider state competes with the primary workflow.

### P1 · Connection and source concepts are split

The home card reports connected providers, the source selector chooses a corpus and the Samples group exposes local fixtures. These are related but presented as separate systems.

**Impact**

- A user may not know whether to connect a provider, browse a folder or choose a sample.
- The default target `Demo files` is helpful, but the surrounding choices dilute it.

### P2 · Historical reports are too prominent on an empty workspace

Recent scans are useful after the first scan. On a new workspace they should yield to a short “Try the demo” flow and a clear “Create project” action.

## Ordered task list

### 1. Make the demo the default first-run path

- Add a curated `demo/` corpus with 6–10 small, readable files.
- Include one intentional contradiction, one supporting document and one unrelated document.
- Add a short demo description and a recommended prompt.
- Keep total demo size small enough for an immediate preview and fixture scan.
- Make the first prompt target Demo files automatically when no project or prior target exists.

**Acceptance**

Opening a fresh workspace shows one recommended demo action. The preview identifies the included files and the fixture scan returns a useful cited result without external credentials.

### 2. Reduce the default home hierarchy

- Keep the unified prompt as the primary control.
- Collapse connected sources, projects and recent scans into secondary sections on first run.
- Keep one prominent action row with `Try the demo`, `Create project` and `Connect a source`.
- Move Quick scan into the action row and remove duplicate entry points where possible.

**Acceptance**

At desktop and 360px widths, the first viewport communicates one clear next action and the prompt remains reachable without scrolling through operational cards.

### 3. Replace the Samples list with a single Demo entry

- Remove Settlement audit, Atlas work graph and Atlas knowledge from the default sidebar.
- Keep them available under an operator-only or “More samples” section.
- Label the remaining entry `Demo workspace` or `Try the demo`.
- Show sample metadata only after the user opens the sample picker.

**Acceptance**

The sidebar has no generated-corpus entries on a fresh workspace. Existing fixture routes remain available for tests and deliberate selection.

### 4. Make the demo tell the user what to ask

- Add two or three demo prompt chips tied to the curated files.
- Explain that the demo is local or fixture-backed and does not send data externally.
- Show expected output shape, including citations and findings, before the first scan.

**Acceptance**

A first-time user can click one prompt, review the target, run it and understand why the result is useful.

### 5. Reframe provider status

- Change `Configured` to a capability label such as `AI ready` when a live key is present.
- Use `Demo mode` for the fixture analyzer.
- Use `Needs setup` only when an action requiring live AI is attempted.
- Keep detailed provider diagnostics in Connections or an operator panel.

**Acceptance**

The default screen answers whether the next action will use demo mode or live AI without exposing environment-variable terminology.

### 6. Consolidate source entry points

- Treat local folders, GitHub and other providers as choices in one source picker.
- Keep provider connection status beside the provider choice.
- Avoid showing the same target in the prompt selector, Samples list and home cards unless the label and purpose differ clearly.

**Acceptance**

The user can connect a provider, select its source and return to the prompt without navigating between competing source systems.

### 7. Defer historical and operational content

- Hide Recent scans until at least one scan exists, or place it behind a collapsed `History` section.
- Keep generated stress corpora and settlement-specific workflows out of the first-run surface.
- Preserve direct URLs and test fixtures for engineering use.

**Acceptance**

An empty workspace feels intentional. A returning workspace still exposes recent reports within one action.

### 8. Add regression coverage before implementation changes

- Add browser checks for fresh workspace, demo prompt, collapsed sections and 360px layout.
- Assert that the legacy Ask/Plan selector remains absent.
- Assert that generated sample buttons are not visible in the default state.
- Keep connection checks for GitHub, local browsing and unconfigured providers.

**Acceptance**

The Rust suite, ignored Chromium suite and Python suite all pass. The browser test fails if internal sample labels leak into the default navigation.

## Recommended implementation order

1. Curated demo corpus and first-run target
2. Home hierarchy and action row
3. Samples navigation cleanup
4. Demo prompt guidance
5. Provider status wording
6. Source picker consolidation
7. History and operator-sample deferral
8. Browser regression coverage and visual review

## Constraints carried forward

- Keep one AI prompt with automatic intent detection.
- Keep review before project creation or scans.
- Keep source selection explicit for questions.
- Do not make live provider calls part of automated tests.
- Keep GitHub and local folder behavior working.
- Keep internal corpora available for deliberate audit and engineering workflows.
