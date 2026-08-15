# Build, PWA & Deployment

## Table of Contents
- [No frontend build step](#no-frontend-build-step)
- [Static hosting still works](#static-hosting-still-works)
- [Package contents](#package-contents)
- [Quick-install script caveat](#quick-install-script-caveat)
- [PWA manifest](#pwa-manifest)
- [Deployment checklist](#deployment-checklist)


## No frontend build step

Prefrontal has no webpack, Vite, JSX, TypeScript, bundler, or compile step. The browser loads `index.html`, `style.css`, `app.js`, and the vendored libraries directly. Editing a file and refreshing the page is the frontend development loop.

`server.js` does not change that. It is a small zero-dependency Node HTTP file server with `/api/config` and `/api/proxy` endpoints. The current `package.json` contains:

```json
{
  "main": "server.js",
  "scripts": {
    "start": "node server.js",
    "dev": "node server.js"
  }
}
```

Run it with:

```bash
npm start
```

The default URL is `http://localhost:3000`; `PORT` can override it.

## Static hosting still works

The app can still be hosted as plain files:

```bash
python3 -m http.server 8000
npx serve .
```

On a static host, `/api/config` is unavailable, so server-loaded `.env` keys do not work. Manual API keys and direct browser-to-provider requests still work where the provider permits CORS. See [Proxy Server & API Keys](Proxy-Server-and-API-Keys) before exposing the server endpoints publicly.

The AI backend is separate from the frontend. A browser setting such as `http://localhost:11434` resolves on the visitor's own machine, not on the machine hosting the static files.

## Package contents

The `files` field currently includes the files needed by the launcher and browser:

```json
[
  "app.js",
  "server.js",
  "index.html",
  "style.css",
  "manifest.json",
  "vendor",
  ".env.example"
]
```

`.env` itself is not part of the package and must never be committed. `node_modules` is only a local install artifact; the frontend does not load anything from it.

## Quick-install script caveat

`install.sh` fetches `app.js`, `index.html`, `style.css`, `manifest.json`, `package.json`, `package-lock.json`, `server.js`, `.env.example`, and the vendor files. It intentionally skips repository docs and CI files. Since the script downloads all required files (and the server has zero dependencies), a directory created by that script is fully ready to run via `npm start`.

## PWA manifest

`manifest.json` declares the app name, standalone display mode, portrait orientation, theme/background colors, and two icons:

```json
{
  "start_url": "/",
  "display": "standalone",
  "icons": [
    { "src": "icons/icon-192.png", "sizes": "192x192" },
    { "src": "icons/icon-512.png", "sizes": "512x512" }
  ]
}
```

The manifest makes the app eligible for installation prompts, but there is no service worker registered in the current frontend. It therefore does not provide a cache-first offline install from a cold start. The referenced `icons/` directory should also be checked when packaging a release; missing icons reduce PWA quality.

## Deployment checklist

- Use `npm start` for a private local instance that needs `.env` loading.
- Use a static host when you only need the browser UI and manually configured providers.
- Configure CORS on local/LAN AI servers when the page origin differs; for example, Ollama may need `OLLAMA_ORIGINS` configured.
- Keep `.env` out of version control.
- Do not expose the current unauthenticated `/api/proxy` endpoint to untrusted users.
- Remember that cloud provider requests currently originate in the browser; `.env` is not a complete secret boundary until the client is changed to use a hardened server proxy.
