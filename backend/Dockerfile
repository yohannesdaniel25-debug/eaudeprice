FROM python:3.13-slim AS base
RUN pip install --no-cache-dir uv==0.11.32
# Keep the packages outside /app, so mounting the source code there does not hide them.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./

# Local development: includes test tools, and compose mounts the source code.
FROM base AS dev
RUN uv sync --locked
COPY . .

# Production: no test tools, and not running as root limits the damage of a break-in.
FROM base AS prod
RUN uv sync --locked --no-dev --compile-bytecode
COPY . .
RUN useradd --no-create-home app
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
