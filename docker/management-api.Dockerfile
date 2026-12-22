# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY management/backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY management/backend ./
RUN useradd --system --no-create-home app && chown -R app /app
USER app
# Railway mengakhiri TLS di tepi; skema dan alamat asli dibaca dari header yang diteruskannya.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
