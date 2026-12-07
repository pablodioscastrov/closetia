FROM python:3.12-slim
ARG CON_EXTRAS=0
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt requirements-extra.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
 && if [ "$CON_EXTRAS" = "1" ]; then pip install --no-cache-dir -r requirements-extra.txt; fi
COPY app ./app
COPY models ./models
RUN useradd -m ia && chown -R ia /srv
USER ia
EXPOSE 8001
HEALTHCHECK --interval=15s --timeout=3s --retries=5 CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8001/salud')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "2"]
