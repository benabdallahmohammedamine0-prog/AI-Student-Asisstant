# Next.js web app. Build from the repository root (npm workspaces):
#   docker build -f apps/web/Dockerfile .
FROM node:24-slim AS build
WORKDIR /repo
COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/
COPY packages/shared/package.json packages/shared/
RUN npm ci --workspace apps/web --include-workspace-root

COPY packages/shared packages/shared
COPY apps/web apps/web
# Read at build time: the /api/v1 rewrite target and the operator shown in the legal
# pages (docs/legal.md). None of these is a secret.
ARG API_INTERNAL_URL=http://api:8000
ARG LEGAL_OPERATOR=
ARG LEGAL_CONTACT_EMAIL=
ENV API_INTERNAL_URL=$API_INTERNAL_URL \
    LEGAL_OPERATOR=$LEGAL_OPERATOR \
    LEGAL_CONTACT_EMAIL=$LEGAL_CONTACT_EMAIL \
    NEXT_TELEMETRY_DISABLED=1
RUN npm run build --workspace apps/web

FROM node:24-slim
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
WORKDIR /repo
COPY --from=build /repo /repo
USER node
EXPOSE 3000
CMD ["npm", "run", "start", "--workspace", "apps/web", "--", "-p", "3000"]
