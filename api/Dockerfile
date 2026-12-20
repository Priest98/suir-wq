FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir fastapi uvicorn sqlalchemy psycopg2-binary
COPY api/ api/
COPY web/data/ web/data/
CMD ["uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]
