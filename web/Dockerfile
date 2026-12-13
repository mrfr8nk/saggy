# Web-only image: runs just the Fundo AI site (web/app.py) with its fundo/agent engine.
# No WhatsApp bot, no webhook — deploy this service when you want the site on its own.
#   gunicorn target: web.app:create_app()
#   Render: set DATA_DIR=/data (persistent disk) so accounts/payments/library survive restarts.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 DEBIAN_FRONTEND=noninteractive

# CLI tools the AI tools use (PDF generation/conversion, audio, images, OCR).
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg curl ca-certificates git poppler-utils qpdf imagemagick tesseract-ocr \
        fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .

# Point persistence at the mounted disk (Render "disk" -> /data).
ENV DATA_DIR=/data
RUN mkdir -p /data

EXPOSE 8080
CMD ["sh", "-c", "exec gunicorn -w 1 --threads 16 --timeout 120 -b 0.0.0.0:${PORT:-8080} 'web.app:create_app()'"]
