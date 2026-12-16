# Backend image: Python 3.14 + dependencies installed by uv from the lockfile.

FROM python:3.15-slim

# Official way to get uv inside an image: copy the binary from its image.
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# Dependencies first: this layer is cached until pyproject.toml or uv.lock change.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Application code last, so code edits do not reinstall dependencies.
COPY app ./app
# Migrations travel with the image so `alembic upgrade head` can run inside the container.
COPY alembic.ini ./
COPY migrations ./migrations

# Do not run as root inside the container.
RUN useradd --create-home --uid 1000 appuser
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/v1/health', timeout=2).status == 200 else 1)"]

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
