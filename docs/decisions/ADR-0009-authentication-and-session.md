# ADR-0009: Authentication - JWT in an httpOnly cookie, Argon2 passwords, lockout and rate limit

- **Status:** Accepted (owner decisions D8 to D11, 2026-12-16)
- **Date:** 2026-12-16

## Context

The MVP needs sign-in with five roles, a Viewer that gets 403 when editing, and a 429 on the
sixth login attempt within a minute (ROADMAP). The web app and the API share one origin: nginx
forwards `/api` to the backend (ADR-0006). Swagger and API clients must also be able to sign in.

## Decision

- **Passwords:** Argon2id via pwdlib. Only the hash is stored. Rules: 12 to 128 characters, not
  containing the e-mail name, no leading or trailing space (length over composition, as in
  NIST SP 800-63B).
- **Token:** a JWT signed with HS256, valid for 60 minutes (`JWT_ACCESS_TOKEN_EXPIRE_MINUTES`),
  with `sub`, `role`, `type`, `iat`, `exp` and `jti`. Decoding accepts HS256 only. The API
  refuses to start if `JWT_SECRET_KEY` is missing, shorter than 32 characters or `change-me`.
- **Web app (D8):** `POST /api/v1/auth/login` puts the token in the `ooad_session` cookie with
  `HttpOnly`, `Secure`, `SameSite=Strict` and `Path=/api`. Page scripts cannot read it, so an
  XSS bug cannot steal the session, and other sites cannot send it (CSRF).
- **Swagger and API clients:** `POST /api/v1/auth/token` (OAuth2 password form) returns the token
  in the body; it is sent as `Authorization: Bearer`. The header wins when both are present.
- **Every request** reloads the user: a deactivated or deleted user loses access at once, even
  with a valid token.
- **No refresh token (D9):** after 60 minutes the user signs in again. Refresh tokens stay in the
  backlog.
- **Brute force:** 5 wrong passwords in a row lock the account for 15 minutes (protects each
  account whatever the IP); 5 attempts per minute per IP on the login endpoints (slowapi, the
  sixth gets 429 with `Retry-After: 60`).
- **No user enumeration:** every refused sign-in returns the same 401 message, and an unknown
  e-mail still spends the time of one Argon2 check. The real reason goes to `audit_logs`.
- **Audit:** `LOGIN`, `LOGIN_FAILED` (with reason), `LOGOUT` and user `CREATE` are recorded.
- **Users (D10):** created with `python -m app.cli create-user` (password typed, not echoed) or
  `create-demo-users` (one per role, password from `DEMO_USERS_PASSWORD` in `.env`). No password
  is ever in the repository.

## Consequences

- Logout removes the cookie; a bearer token copied by an API client stays valid until it expires.
  Revocation (a deny list of `jti`) is possible later without changing the token format.
- The rate limit is kept in memory: it resets when the API restarts and is per process. Enough
  for one container; several replicas would need Redis.
- Behind nginx, uvicorn trusts `X-Forwarded-For` (`--forwarded-allow-ips "*"`), which is safe only
  because port 8000 is published on 127.0.0.1. A public deployment must list the proxy's address.
- `Secure` cookies need HTTPS; browsers make an exception for `localhost`, so local development
  works. `AUTH_COOKIE_SECURE=false` exists only for unusual local setups.

## Alternatives considered

- **Token in `localStorage`:** simplest for a SPA, but any XSS bug can read it.
- **Token in memory only:** safe from XSS, but every page reload signs the user out.
- **Server-side sessions in the database:** easy revocation, but one more table and a lookup per
  request; JWT keeps the API stateless and is a common interview topic.
