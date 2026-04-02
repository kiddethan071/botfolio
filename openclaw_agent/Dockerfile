FROM python:3.12-slim

# Prevent .pyc files and buffer stdout for immediate log visibility.
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /agent

# System deps for pandas/numpy (C extension build) and yfinance.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# No host filesystem mounts. No write access to host.
# Network access is limited to the internal Docker network at runtime.
# Allowed outbound domains (enforced at network level, documented here):
#   - data.alpaca.markets       (market-data skill)
#   - query2.finance.yahoo.com  (market-data fallback)
#   - api.anthropic.com         (strategy-analyzer, Claude Haiku)
#   - django:8000               (trade-orchestrator, internal only)

CMD ["python", "main.py"]
