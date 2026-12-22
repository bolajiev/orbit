# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS dashboard-build
WORKDIR /app/apps/dashboard
ENV NEXT_TELEMETRY_DISABLED=1 ORBIT_API_URL=http://127.0.0.1:8010
COPY apps/dashboard/package.json ./
RUN npm install --no-audit --no-fund
COPY apps/dashboard/ ./
RUN npm run build

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    ORBIT_DATA_DIR=/data/orbit \
    ORBIT_API_URL=http://127.0.0.1:8010 \
    ORBIT_APP_ENV=production
WORKDIR /opt/orbit

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl libstdc++6 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=node:22-bookworm-slim /usr/local/bin/node /usr/local/bin/node
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY agent ./agent
COPY scripts ./scripts
COPY docs ./docs
COPY apps/dashboard/package.json ./apps/dashboard/package.json
COPY apps/dashboard/next.config.mjs ./apps/dashboard/next.config.mjs
COPY apps/dashboard/public ./apps/dashboard/public
COPY --from=dashboard-build /app/apps/dashboard/.next ./apps/dashboard/.next
COPY --from=dashboard-build /app/apps/dashboard/node_modules ./apps/dashboard/node_modules

RUN useradd -m -u 10001 orbit \
    && mkdir -p /data/orbit \
    && chown -R orbit:orbit /data/orbit /opt/orbit \
    && chmod +x /opt/orbit/scripts/*.sh

USER orbit
EXPOSE 3010
VOLUME ["/data/orbit"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8010/api/health >/dev/null && curl -fsS http://127.0.0.1:3010/login >/dev/null || exit 1

CMD ["/opt/orbit/scripts/start_prod.sh"]
