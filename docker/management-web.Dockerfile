# syntax=docker/dockerfile:1
# Web Management dibangun di atas pustaka web admin (web/) sebagai pos-web, supaya komponen dan tampilannya sama.
FROM node:22-bookworm-slim AS build
WORKDIR /app/management/web
COPY web ./pos-web
COPY management/web ./
RUN cd pos-web && npm ci --no-audit --no-fund
# Satu salinan svelte dan kit untuk komponen POS dan halaman Management (sama dengan tautan node_modules di lokal).
RUN ln -s pos-web/node_modules node_modules && node node_modules/vite/bin/vite.js build

FROM node:22-bookworm-slim
ENV NODE_ENV=production MANAGEMENT_BRAND_ANSWERS=/app/brand-answers.yml
WORKDIR /app
COPY --from=build --chown=node:node /app/management/web/build ./build
COPY --from=build --chown=node:node /app/management/web/pos-web/node_modules ./node_modules
COPY --chown=node:node .copier-answers.yml ./brand-answers.yml
USER node
CMD ["node", "build"]
