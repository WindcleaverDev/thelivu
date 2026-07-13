FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV UV_SYSTEM_PYTHON=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH="/root/.local/bin:${PATH}"

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY agent ./agent
COPY api ./api
COPY ingestion ./ingestion
COPY scripts ./scripts
COPY data/source_links/*.matched.jsonl ./data/source_links/
COPY data/source_links/*.matched.summary.json ./data/source_links/

EXPOSE 7860

CMD ["uv", "run", "python", "scripts/start_api.py"]
