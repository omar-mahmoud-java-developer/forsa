# Forsa in one image: the dashboard (built with Node in stage 1) + the Python app.
#   docker compose up                       -> dashboard on http://localhost:8000
#   docker build --build-arg WITH_LINKEDIN=1 -> also the pinned LinkedIn MCP server and its browser (bigger image)

# ---- stage 1: build the dashboard -------------------------------------------------------------
FROM node:22-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npx tsc -b && npx vite build --outDir /out --emptyOutDir

# ---- stage 2: the app -------------------------------------------------------------------------
# Base image pinned by digest (python:3.12-slim).
FROM python@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b
ARG WITH_LINKEDIN=0
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    FORSA_HOME=/data FORSA_HOST=0.0.0.0 FORSA_PORT=8000 FORSA_ALLOWED_HOSTS=localhost \
    PLAYWRIGHT_BROWSERS_PATH=/opt/browsers

WORKDIR /app
COPY pyproject.toml README.md LICENSE NOTICE THIRD_PARTY_LICENSES ./
COPY src ./src
COPY --from=web /out ./src/forsa/web
# Direct dependencies are pinned in pyproject.toml.
# hadolint ignore=DL3013
RUN if [ "$WITH_LINKEDIN" = "1" ]; then \
      pip install ".[linkedin,llm]" && (patchright install --with-deps chromium || true) \
      && mkdir -p /usr/share/licenses/mcp-server-linkedin \
      && cp /usr/local/lib/python3.12/site-packages/mcp_server_linkedin-*.dist-info/licenses/* /usr/share/licenses/mcp-server-linkedin/; \
    else pip install ".[llm]"; fi \
 && mkdir -p /opt/browsers
COPY LICENSE NOTICE THIRD_PARTY_LICENSES /usr/share/licenses/forsa/

# Security: pick up the fixed zlib from Debian (the pinned base image can lag behind security updates).
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends --only-upgrade zlib1g \
 && rm -rf /var/lib/apt/lists/*

# Your data lives in /data (a Docker volume): config, profile, CV, database, tailored CVs. Never baked in.
RUN useradd --create-home --uid 1000 runner && mkdir -p /data && chown -R runner /data /opt/browsers
USER 1000
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4); sys.exit(0)"
ENTRYPOINT ["forsa"]
CMD ["serve"]
