FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/app/.cache/huggingface \
    PORT=7860

RUN useradd -m -u 1000 user
WORKDIR /app

# Install CPU-only PyTorch first to avoid multi-GB CUDA dependencies
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=user:user app.py .
COPY --chown=user:user data/ data/
COPY --chown=user:user scripts/ scripts/

RUN mkdir -p /app/db /app/.cache/huggingface && chown -R user:user /app
USER user

# Pre-download BAAI/bge-base-en-v1.5 and build ChromaDB (db/chroma.sqlite3 is gitignored)
RUN python scripts/03_build_vector_db.py

EXPOSE 7860

CMD ["sh", "-c", "exec gunicorn --workers 1 --threads 2 --bind 0.0.0.0:${PORT:-7860} --timeout 120 app:app"]
