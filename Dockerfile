# The HuMeta Portal in a container, so it can run on any server or cloud host, not only Streamlit Community Cloud.
#
#   docker build -t humeta .
#   docker run --rm -p 8501:8501 humeta          # then open http://localhost:8501
#
# Everything works without secrets except signing in and submitting items for review. To turn those on, give the
# container the same secrets the hosted app uses (README, "Secrets Deployment Configuration") as a secrets.toml file:
#
#   docker run --rm -p 8501:8501 -v /path/to/secrets.toml:/app/.streamlit/secrets.toml:ro humeta
#
# Never build secrets into the image.
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencies first, so the image rebuilds quickly when only the code changes
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Run as an ordinary user, not root
RUN useradd --create-home --uid 10001 humeta && chown -R humeta /app
USER humeta

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=4).read().strip() == b'ok' else 1)"

CMD ["streamlit", "run", "openscience.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
