# ADR-0006: Frontend calls the API on its own origin through a proxy

- **Status:** Accepted
- **Date:** 2026-12-15

## Context

The React app and the FastAPI backend run as separate services on different ports. A browser treats different ports as different origins, so direct calls from `http://localhost:8080` to `http://localhost:8000` require CORS headers, and every new environment (local, Docker, Azure) needs its own allowed-origins list and its own API URL baked into the frontend build.

## Decision

The frontend always calls relative URLs under `/api/v1`. A reverse proxy on the frontend's origin forwards `/api/` to the backend:

- `npm run dev`: the Vite dev server proxy (`vite.config.ts`, target `VITE_API_PROXY_TARGET`, default `http://localhost:8000`);
- Docker Compose: nginx in the frontend container (`frontend/nginx.conf`) forwards to `http://backend:8000`.

The backend still enables CORS for the origins listed in `CORS_ORIGINS`, restricted to the methods and headers the API uses, for tools or clients that call it directly.

## Consequences

- The same frontend build works in every environment; no API URL is compiled into it.
- No CORS preflight requests in normal use, and cookies would work without cross-site rules if ever needed.
- nginx also serves the static files with cache headers and basic security headers.
- One more hop per API request inside Docker; negligible at this scale.

## Alternatives considered

- **Direct calls with CORS only:** works, but ties each build to an API URL and adds preflight requests.
- **Serving the React build from FastAPI:** one container fewer, but mixes static hosting into the API process and makes the backend image depend on Node.js tooling.
