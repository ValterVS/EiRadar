FROM python:3.12-slim-bookworm AS dependencies
WORKDIR /app
ARG UV_VERSION=0.13.9
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
RUN python -m pip install --no-cache-dir "uv==${UV_VERSION}"
COPY apps/api/pyproject.toml apps/api/uv.lock ./
RUN uv sync --locked --python /usr/local/bin/python --no-dev --no-install-project

FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=dependencies /app/.venv /app/.venv
COPY apps/api/eiradar ./eiradar
COPY apps/api/alembic.ini ./
COPY apps/api/migrations ./migrations
USER 10001:10001
EXPOSE 8100
CMD ["uvicorn", "eiradar.main:app", "--host", "0.0.0.0", "--port", "8100", "--no-access-log", "--no-proxy-headers"]
