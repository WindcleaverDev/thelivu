# Deployment Notes

Target backend deployment: Hugging Face Docker Space running FastAPI.

Live API:

```text
https://krishww-thelivu-api.hf.space
```

## Local Production Command

```bash
uv run uvicorn api.main:app --host 0.0.0.0 --port 7860
```

## Docker

Build locally:

```bash
docker build -t thelivu-api .
```

Run locally:

```bash
docker run --rm -p 7860:7860 \
  -e GROQ_API_KEY="$GROQ_API_KEY" \
  -e GEMINI_API_KEY="$GEMINI_API_KEY" \
  thelivu-api
```

## Required Runtime Files

For v1, the backend needs:

- `db/` Chroma index for retrieval
- `data/source_links/*.matched.jsonl` for current Sansad eLibrary citation links
- application code under `agent/`, `api/`, and `ingestion/`

The runtime citation path resolves current source URLs from matched-only source-link files, so Chroma does not need to be rebuilt just to expose current Sansad links.

The app reads the Chroma path from:

```bash
THELIVU_DB_DIR
```

If unset, it defaults to local `./db`.

## Excluded Files

Do not ship:

- `data/raw/`
- `data/chunks/`
- `data/source_links/cache/`
- `data/source_links/*.review.jsonl`
- `logs/`
- `data/cache/`

## Chroma Index Artifact

The local Chroma index is large, so it should live outside the Docker image.

Dataset repo:

```text
krishww/thelivu-index
```

Recommended Space setup:

- let `scripts/start_api.py` download the dataset-backed index on startup when `db/chroma.sqlite3` is missing
- optionally set `THELIVU_DB_DIR` to a mounted/downloaded `db` path
- keep the Docker image focused on code and small matched source-link files

Startup behavior:

- if `THELIVU_DB_DIR/chroma.sqlite3` exists, the API starts immediately
- otherwise, the app downloads `db/**` from `THELIVU_INDEX_REPO_ID`
- default `THELIVU_INDEX_REPO_ID` is `krishww/thelivu-index`
- default `THELIVU_DB_DIR` is local `./db`

## Secrets

Set these in the Hugging Face Space settings:

- `GROQ_API_KEY`
- `GEMINI_API_KEY`

Optional:

- `HF_TOKEN`
- `THELIVU_INDEX_REPO_ID`
- `THELIVU_DB_DIR`
- `THELIVU_CORS_ORIGINS`
