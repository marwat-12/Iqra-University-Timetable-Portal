FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

EXPOSE 8000
# seed_demo.py is idempotent: it prepares the published Fall demo on a
# fresh container and does nothing when the demo already exists.
CMD ["sh", "-c", "python seed_demo.py && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
