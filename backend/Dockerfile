FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /srv

# Pinned dependencies first so this layer is cached until requirements.txt changes.
# PyAV, Pillow and pypdf ship wheels, so no system packages are needed.
COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY app ./app
COPY scripts ./scripts

# Never copy .env: configuration comes from the host's environment variables.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
# Render sets $PORT. App factory wiring reads settings from the environment.
CMD ["sh", "-c", "uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8000}"]
