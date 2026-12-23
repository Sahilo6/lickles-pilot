# Lickles ops: the web app, the MOCK portals and the robot in one image.
# No client data is in the image. The workbooks come from a private S3 bucket at start.
FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright HOST=0.0.0.0 PORT=8080 TZ=Asia/Kolkata

WORKDIR /app
COPY requirements.txt .
# LibreOffice Calc (no GUI) lets Fix all recalculate the corrected copies and check them again
# before handing them over, on AWS as on the laptop.
RUN pip install -r requirements.txt \
 && python -m playwright install --with-deps chromium \
 && apt-get install -y --no-install-recommends tzdata libreoffice-calc-nogui \
 && rm -rf /var/lib/apt/lists/*

COPY . .
RUN useradd --create-home app && mkdir -p /app/data/real /app/runtime && chown -R app /app/data /app/runtime
USER app

EXPOSE 8080
CMD ["python", "deploy/start.py"]
