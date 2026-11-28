FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
# This service has no CUDA device; install the CPU wheel before the remaining
# dependencies so pip does not pull the much larger CUDA runtime packages.
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY migrations ./migrations
COPY alembic.ini ./alembic.ini

EXPOSE 8000

# Automatically run Alembic migrations on startup, then launch Uvicorn with dynamic $PORT support
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]

