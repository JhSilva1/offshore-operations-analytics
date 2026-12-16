# Frontend image in two stages:
#   1. build: Node installs dependencies and runs `npm run build` (type check + Vite bundle);
#   2. serve: nginx serves the static files and forwards /api to the backend.
# The final image has no Node.js and no source code, only the built files.

FROM node:26-alpine AS build
WORKDIR /app

# Dependencies first, cached until package.json or package-lock.json change.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build


FROM nginxinc/nginx-unprivileged:stable-alpine AS serve
# nginx-unprivileged runs as a non-root user and listens on 8080.
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=5 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/ || exit 1
