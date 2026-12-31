FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --gid 10001 videoipc

# The worker image contains only codec/transport code, no web or database code.
FROM base AS media-worker
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 10002 --gid 10001 mediauser \
    && install -d -m 0770 -o 10002 -g 10001 /run/unordinary-media
COPY app/__init__.py app/environment.py app/media_codec.py app/media_protocol.py app/media_worker.py ./app/
RUN chmod 755 /app /app/app && chmod -R u=rwX,go=rX /app/app
USER 10002:10001
RUN python -c 'from app.media_worker import Handler; assert Handler is not None'
CMD ["python", "-m", "app.media_worker"]

# Default build target preserves standalone web smoke/startup behavior.
FROM base AS web
ENV UNORDINARY_DB=/data/unordinary.sqlite3 UNORDINARY_MEDIA_SOCKET=/run/unordinary-media/worker.sock
RUN useradd --system --uid 10001 --gid 10001 appuser \
    && install -d -m 0750 -o 10001 -g 10001 /data
COPY app ./app
RUN chmod 755 /app && chmod -R u=rwX,go=rX /app/app
USER 10001:10001
RUN python -c 'from app.main import app; assert app is not None' \
    && ! command -v ffmpeg && ! command -v ffprobe
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
