# Browser worker image (Phase 4): the backend plus Playwright and Chromium, for connectors
# with the `browser` execution strategy (Facebook Marketplace). Runs only the browser queue.
FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PLAYWRIGHT_BROWSERS_PATH=/opt/playwright \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

COPY pyproject.toml uv.lock ./
# Playwright's bundled Node driver needs libatomic1, which its dependency list misses on this
# Debian release, so install it before running `playwright install`.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && uv sync --frozen --no-dev --no-install-project --extra browser \
    && playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/*

COPY . .

RUN useradd --system --uid 10001 --home /app mps && chown -R mps /app
USER mps

CMD ["python", "-m", "workers.main", "--queue", "browser"]
