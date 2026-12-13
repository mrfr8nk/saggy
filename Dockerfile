FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 DEBIAN_FRONTEND=noninteractive

# CLI tools the agent (and the pdf skill) use. Render's native Python runtime can't apt-get these.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg git curl ca-certificates poppler-utils qpdf tesseract-ocr imagemagick jq zip unzip nodejs npm ripgrep fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg \
        -o /usr/share/keyrings/cloudflare-main.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main" \
        > /etc/apt/sources.list.d/cloudflared.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends cloudflared \
    && rm -rf /var/lib/apt/lists/*

# Headless Chromium so the agent can screenshot the apps it builds (adds ~400 MB; build with --build-arg WITH_BROWSER=0 to skip)
ARG WITH_BROWSER=1
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers
RUN if [ "$WITH_BROWSER" = "1" ]; then pip install playwright && playwright install --with-deps chromium && chmod -R a+rX /opt/pw-browsers; fi

# Unprivileged user that every agent shell command runs as (the bot itself stays root so it can
# drop privileges, and so its environment/secrets and database are unreadable to those commands).
RUN groupadd -g 1001 sandbox && useradd -u 1001 -g 1001 -m -s /bin/bash sandbox

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .

ENV DATA_DIR=/data SANDBOX_UID=1001 SANDBOX_GID=1001 AUTO_SETUP_TOOLS=0
RUN mkdir -p /data

# One worker on purpose: chat sessions, shells, browsers and the scheduler live in this process. Threads give the concurrency.
EXPOSE 8080
CMD ["sh", "-c", "exec gunicorn -w 1 --threads 32 --timeout 120 -b 0.0.0.0:${PORT:-8080} 'bot:create_app()'"]
