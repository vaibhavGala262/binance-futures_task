FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app/trading_bot

RUN mkdir -p /app/trading_bot/logs

ENTRYPOINT ["python", "-m", "trading_bot.cli"]
