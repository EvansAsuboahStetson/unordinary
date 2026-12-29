FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UNORDINARY_DB=/data/unordinary.sqlite3
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --uid 10001 appuser && mkdir /data && chown appuser /data
COPY app ./app
# Git checkouts can inherit a restrictive host umask. Normalize only image code;
# keep the application non-root, the database separate, and secrets excluded.
RUN chmod 755 /app && chmod -R u=rwX,go=rX /app/app
USER appuser
# Fail the build if the runtime user cannot import the application.
RUN python -c 'from app.main import app; assert app is not None'
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
