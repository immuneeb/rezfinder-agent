# RezFinder Telegram Bot with Browser Streaming
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    # Browser dependencies
    chromium \
    chromium-driver \
    # VNC and display
    xvfb \
    x11vnc \
    fluxbox \
    # noVNC
    novnc \
    websockify \
    # Supervisor for process management
    supervisor \
    # Utilities
    curl \
    wget \
    git \
    # Clean up
    && rm -rf /var/lib/apt/lists/*

# Set up display
ENV DISPLAY=:99
ENV CHROMIUM_PATH=/usr/bin/chromium

# Create app directory
WORKDIR /app

# Copy requirements first for caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browsers
RUN playwright install chromium
RUN playwright install-deps chromium

# Copy application code
COPY . .

# Copy supervisor config
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# Expose ports
EXPOSE 6080 5900

# Start supervisor (manages all processes)
CMD ["/usr/bin/supervisord", "-c", "/etc/supervisor/conf.d/supervisord.conf"]
