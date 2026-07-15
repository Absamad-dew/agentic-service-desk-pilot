FROM python:3.12-slim

WORKDIR /app
COPY . /app

# Public container builds use the tagged source archive. Local development uses
# an editable adjacent checkout as documented in README.md.
RUN python -m pip install --no-cache-dir \
    "https://github.com/Absamad-dew/ruagent-compat/archive/refs/tags/v0.2.0.zip" \
    && python -m pip install --no-cache-dir .

ENV SERVICE_DESK_DB=/data/service_desk.sqlite3
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz')"
CMD ["uvicorn", "service_desk.api:app", "--host", "0.0.0.0", "--port", "8000"]
