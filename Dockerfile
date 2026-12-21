# Lean production image for the FastAPI app
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Run as an unprivileged user
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /data/uploads && chown -R app:app /data

COPY requirements.txt .
RUN pip install -r requirements.txt

# Application source (see .dockerignore: no .env, data, tests or .git)
COPY --chown=app:app . .

USER app

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=4)" || exit 1

# --proxy-headers: trust X-Forwarded-* from Caddy (the app port is not published outside the Docker network)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
