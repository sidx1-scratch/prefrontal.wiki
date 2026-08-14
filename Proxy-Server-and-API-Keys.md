# Proxy Server & API Keys

The `features` branch adds `server.js`, a small Express process that serves the frontend and provides a guarded provider proxy. It is not a frontend build step: `app.js`, `style.css`, `index.html`, and the vendor files are still served as-is.

## Starting the server

```bash
cp .env.example .env
# edit .env, then:
npm install
npm start
```

`package.json` runs `node server.js`. The server listens on `process.env.PORT` or port `3000`, uses `dotenv` to load `.env`, accepts JSON bodies up to 50 MB, serves the repository directory with `express.static()`, and falls back to `index.html` for unmatched GET routes.

The environment variable names in `.env.example` are:

```dotenv
OPENROUTER_API_KEY=
OPENAI_API_KEY=
GROQ_API_KEY=
TOGETHER_API_KEY=
ANTHROPIC_API_KEY=
PROXY_ALLOWED_HOSTS=
PROXY_ALLOW_HTTP=false
PROXY_RATE_LIMIT=60
PORT=3000
```

Anthropic is reported as configured but is not a runtime in the current UI. `PROXY_ALLOWED_HOSTS` is for custom OpenAI-compatible gateways; the built-in provider hosts are allowlisted automatically. HTTP proxying is disabled unless `PROXY_ALLOW_HTTP=true`, and only explicitly allowlisted hosts may use it.

## `GET /api/config`

At startup, `loadServerKeys()` requests `/api/config`. The response contains only booleans such as `openrouterKey: true` plus `hasServerKeys`; it never contains the key values. The browser keeps these availability flags in `serverKeys` so it can decide whether to use the local proxy.

If no server key is available, the user can still enter a manual key in Settings. That manual key is sent directly to the configured provider and is persisted in `prefrontal_settings`, as in the original client-only design.

The endpoint sets `Cache-Control: no-store` because configuration availability can change and should not be cached by an intermediary.

## `POST /api/proxy`

When a configured provider has a server-side key, `fetchBackend()` sends provider requests to `/api/proxy` instead of exposing the key to the browser. The request contains:

```json
{
  "targetUrl": "https://api.openai.com/v1/chat/completions",
  "runtime": "openai_direct",
  "method": "POST",
  "body": {}
}
```

The proxy then:

1. Requires a known runtime and a matching server-side environment key.
2. Accepts only `GET` or `POST`.
3. Parses the URL and checks its origin/path against the runtime's known provider. Custom hosts must be listed in `PROXY_ALLOWED_HOSTS`.
4. Discards client-supplied `Authorization`, `Host`, `Content-Length`, and `Connection` headers.
5. Injects the server-side Bearer token itself.
6. Applies an in-memory per-client-IP request limit (`PROXY_RATE_LIMIT`, 60 requests per minute by default).
7. Preserves SSE response streaming and aborts an upstream request after 120 seconds.

The client uses this path for cloud chat completions, model listing, and image generation when the saved URL matches the runtime's known provider origin. Ollama, local Llama.cpp, custom URLs, and manually keyed requests continue to use direct browser requests.

This prevents the previous arbitrary-URL forwarding and key-leak behavior, but it is still not a complete multi-user authentication system. A public deployment should put the app behind authentication and a trusted reverse proxy, and should consider a distributed rate limiter rather than the process-local map.

## Static-host behavior

If the app is opened from GitHub Pages or another static server, `/api/config` fails and `loadServerKeys()` catches the error. The app continues to work with manually entered keys and direct browser-to-provider requests, subject to CORS. The server-side proxy path is available only when the Express server is serving the frontend.

## Deployment boundary

For a private, single-user local install, `node server.js` plus `.env` keeps provider secrets out of the repository, browser settings, and outbound browser requests. For a shared deployment:

- enable authentication at the hosting/reverse-proxy layer;
- keep `.env` outside version control;
- use HTTPS;
- configure exact custom gateway hosts rather than broad wildcards;
- set a suitable `PROXY_RATE_LIMIT` or replace the in-memory limiter;
- do not enable HTTP proxying unless the target is a trusted LAN host.
