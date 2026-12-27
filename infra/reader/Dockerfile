FROM python:3.12-slim AS model
WORKDIR /model
COPY download.py .
RUN python download.py

FROM python:3.12-slim
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources && \
    apt-get update && apt-get install -y --no-install-recommends poppler-utils tesseract-ocr tesseract-ocr-chi-sim tesseract-ocr-chi-tra libgomp1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir fastapi==0.135.1 uvicorn==0.41.0 onnxruntime==1.23.2 tokenizers==0.22.2 numpy==2.3.5
WORKDIR /srv
COPY --from=model /model /model
ENV OMP_THREAD_LIMIT=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
COPY service.py .
USER 65534
CMD ["uvicorn","service:app","--host","0.0.0.0","--port","8090","--no-access-log"]
