# Proxy Server & API Keys

## Table of Contents
- [Starting the server](#starting-the-server)
- [`GET /api/config`](#get-apiconfig)
- [`POST /api/proxy`](#post-apiproxy)
- [Static-host behavior](#static-host-behavior)
- [Recommended deployment boundary](#recommended-deployment-boundary)


The `features` branch adds `server.js`, a small native Node HTTP process that serves the frontend and exposes two JSON endpoints. It is not a frontend build step: `app.js`, `style.css`, `index.html`, and the vendor files are still served as-is.

## Starting the server

```bash
cp .env.example .env
# edit .env, then:
npm start
```

`package.json` runs `node server.js`. The server listens on `process.env.PORT` or port `3000`, loads `.env` manually, accepts JSON bodies up to 50 MB, serves the repository directory with a native static file handler, and falls back to `index.html` for unmatched GET routes.

The environment variable names in `.env.example` are:

```dotenv
OPENROUTER_API_KEY=
OPENAI_API_KEY=
GROQ_API_KEY=
TOGETHER_API_KEY=
ANTHROPIC_API_KEY=
PORT=3000
```

Only the first four are currently selected by the client's `RUNTIMES` table. The Anthropic variable is logged and reported by the server but there is no Anthropic runtime in the current UI.

## `GET /api/config`

At startup, `loadServerKeys()` requests `/api/config`. The response contains the configured key fields plus `hasServerKeys`, and the browser stores the response in the in-memory `serverKeys` object. `getApiKey()` prefers the current runtime's server-loaded key over the manually entered `state.settings.apiKey`.

Despite the server comment saying that values are not exposed, the current implementation returns the actual environment-variable values in JSON. Consequently, these keys are visible to the browser and to any script with access to the page. `.env` keeps keys out of the repository and out of `localStorage`, but it is **not** a true server-side secret boundary in this version.

If you harden this design, change `/api/config` to return only boolean availability and make the browser call `/api/proxy` for provider requests. Do not treat the current endpoint as suitable for a public, multi-user deployment.

## `POST /api/proxy`

The server also accepts a proxy request shaped like:

```json
{
  "targetUrl": "https://api.example.com/v1/chat/completions",
  "method": "POST",
  "headers": {},
  "body": {}
}
```

It forwards the request with Node's `http` or `https` module, copies the upstream status and content type, and preserves streaming responses by piping the upstream response. The current `app.js` does **not** call this endpoint; all chat, image, model-list, and DuckDuckGo requests are still made directly from the browser.

Because `targetUrl` is client-controlled and there is no authentication, allowlist, rate limit, or SSRF protection, this endpoint should not be exposed to the public internet as-is. A safe proxy implementation should validate allowed origins and paths, strip user-supplied authorization headers, apply authentication/rate limits, and keep provider keys on the server.

## Static-host behavior

If the app is opened from GitHub Pages or another static server, `/api/config` simply fails and `loadServerKeys()` catches the error. The app continues to work with manually entered keys and direct browser-to-provider requests, subject to CORS. This preserves the original static deployment model but removes the `.env` convenience path.

## Recommended deployment boundary

For a private, single-user local install, `node server.js` is a convenient launcher and `.env` avoids persisting keys in the settings object. For a shared deployment, do not rely on the current `/api/config` response: implement authenticated server-side proxying first, then update `app.js` to send provider requests through that proxy rather than exposing credentials to the client.
