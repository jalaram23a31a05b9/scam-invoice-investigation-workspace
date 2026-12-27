FROM python:3.12-slim-trixie
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 STORAGE_DIR=/data
WORKDIR /opt/review
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils tesseract-ocr tesseract-ocr-eng \
 && rm -rf /var/lib/apt/lists/* && useradd --uid 10001 --create-home reviewer \
 && mkdir -p /data && chown reviewer:reviewer /data
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY api api
COPY contracts contracts
COPY migrations migrations
COPY alembic.ini .
COPY tools/initialize.py tools/initialize.py
COPY tools/synthetic.py tools/synthetic.py
USER reviewer
EXPOSE 8000
CMD ["sh","-c","exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
