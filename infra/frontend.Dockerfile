FROM node:24.14.0-bookworm-slim AS base
WORKDIR /site
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm install -g pnpm@11.25.0
COPY package.json pnpm-workspace.yaml pnpm-lock.yaml ./
COPY apps/web/package.json apps/web/
COPY apps/admin/package.json apps/admin/
COPY packages/api-client/package.json packages/api-client/
RUN --mount=type=cache,target=/pnpm/store pnpm install --store-dir /pnpm/store --frozen-lockfile
COPY packages packages
FROM base AS web
COPY apps/web apps/web
RUN pnpm --filter web build
USER node
CMD ["pnpm","--filter","web","start"]
FROM base AS admin-build
COPY apps/admin apps/admin
RUN pnpm --filter admin build
FROM nginx:1.30.1-alpine AS gateway
COPY --from=admin-build /site/apps/admin/dist /usr/share/nginx/html/admin
COPY infra/nginx.conf /etc/nginx/conf.d/default.conf
