# Frontend Decision Record

## Direction

Thelivu should move from Chainlit to a custom React/Vercel frontend backed by the deployed FastAPI API.

The landing-page visual direction comes from:

```text
design_test/thelivu-landing_28.html
```

Keep the search-first, dark civic archive feel:

- Tamil/English brand lockup
- dark background
- teal and restrained gold accents
- tube-light clarity interaction
- minimal, evidence-first language

## API Contract

Frontend calls:

```text
POST https://krishww-thelivu-api.hf.space/query
```

Primary response fields:

- `answer`
- `sources`
- `guardrails`
- `llm`
- `retrieval`
- `cache`
- `latency_ms`

## Page Flow

### Landing

Purpose: first search entry.

Use the existing template as the base. The first screen should be the actual search experience, not a marketing page.

Required elements:

- brand lockup
- search input
- submit button
- coverage label: `Lok Sabha 13-16 · 1999-2019`
- understated navigation to About and future Explore pages

### Answer Workspace

Purpose: read, verify, and refine an answer.

Layout:

- compact query bar at top
- answer body as the main column
- source cards as the right column on desktop
- source cards below answer on mobile

Each answer should show:

- the generated answer
- guardrail status when relevant
- retrieval confidence when low/no data
- cache status only if useful for debugging or internal display
- coverage label: `Lok Sabha 13-16 · 1999-2019`

### Source Cards

Each source card should display:

- citation index
- title
- ministry
- date
- Lok Sabha number
- question type
- MP name
- party/state
- excerpt
- `source_url` when available

Source-link behavior:

- `source_link_status = matched`: show a live Sansad eLibrary link
- `source_link_status = unresolved`: show the metadata/excerpt only and label it `record only`
- never invent or backfill a URL in the frontend

## Latest Questions

The app must not imply current coverage beyond the corpus.

If a user asks for the “latest,” the frontend should make it clear that results are latest within:

```text
Lok Sabha 13-16 · 1999-2019
```

LS17+ expansion is deferred to v2.

## Deferred Frontend Work

These pages are useful but not required for the first custom frontend:

- Explore Ministries
- Explore Members
- Explore Topics
- Explore States
- Explore Sessions
- statistics views
- unresolved source review UI
- LS17+ corpus expansion UI

## First Build Target

Build the smallest complete product:

1. Landing/search page.
2. Answer workspace.
3. Source cards with matched-link handling.
4. Guardrail/no-data states.
5. Mobile responsive layout.
