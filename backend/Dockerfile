FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app

# pytesseract is only a Python wrapper; install the Tesseract OCR engine and
# English language data in the runtime image so report extraction works on Render.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
# This service has no CUDA device; install the CPU wheel before the remaining
# dependencies so pip does not pull the much larger CUDA runtime packages.
RUN pip install --no-cache-dir "torch==2.8.0" "torchvision==0.23.0" --index-url https://download.pytorch.org/whl/cpu
ARG INSTALL_CT_DEPS=false
RUN if [ "$INSTALL_CT_DEPS" = "true" ]; then \
      pip install --no-cache-dir "monai==1.6.2" "nibabel==5.5.0"; \
    fi
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY migrations ./migrations
COPY alembic.ini ./alembic.ini

EXPOSE 8000

# Automatically run Alembic migrations on startup, then launch Uvicorn with dynamic $PORT support
CMD ["sh", "-c", "echo '[startup] Running Alembic migrations...' && alembic upgrade head && echo '[startup] Starting Uvicorn on port '${PORT:-8000}'...' && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]

