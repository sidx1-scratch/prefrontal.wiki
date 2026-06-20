# Build, PWA & Deployment

## There is no build step

```json
{
  "name": "@sidx1-scratch/prefrontal",
  "main": "app.js",
  "scripts": { "start": "npx -y serve ." },
  "files": ["app.js", "src", "index.html", "vendor"]
}
```

`npm start` runs `npx -y serve .` — that's [`serve`](https://www.npmjs.com/package/serve), a zero-config static file server. It does not compile, bundle, minify, or transform anything. It just serves `index.html`, `app.js`, `style.css`, and `vendor/*` exactly as they sit on disk, on `http://localhost:3000` by default. `npm install` only needs to fetch `serve` itself (and its transitive deps) — none of which end up in the shipped app, since nothing is bundled into `app.js`.

This means:
- **Editing `app.js` and refreshing the browser is the entire dev loop.** No watch mode, no HMR, no rebuild — `serve` just re-reads the file from disk on the next request.
- **You can deploy this to literally any static file host** — GitHub Pages, Netlify, a `python -m http.server`, an S3 bucket, nginx serving a directory — since there's nothing server-side beyond serving static files. The `package.json`/npm wrapper exists purely for convenience (one command to get a local server running), not because the app needs Node.js at runtime.

## The `files` field and GitHub Packages distribution

The README documents an "Option 1: Install via GitHub Packages" flow (`npm login --registry=https://npm.pkg.github.com` then `npm install -g @sidx1-scratch/prefrontal`). The `files` array in `package.json` controls exactly what gets published in that npm package — `app.js`, `index.html`, `vendor`, and a (currently nonexistent in this snapshot) `src` directory. `style.css` and `manifest.json` are notably **not** in the `files` list — worth double-checking if you publish a new version and find the installed package's UI is unstyled; the fix would be adding `"style.css"` and `"manifest.json"` to that array.

## PWA: `manifest.json`

```json
{
  "name": "Prefrontal",
  "short_name": "Prefrontal",
  "start_url": "/",
  "display": "standalone",
  "background_color": "#212121",
  "theme_color": "#10a37f",
  "orientation": "portrait-primary",
  "icons": [
    { "src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any maskable" },
    { "src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable" }
  ]
}
```

`display: "standalone"` is what allows "Add to Home Screen" / "Install App" prompts on mobile browsers and desktop Chrome/Edge to launch Prefrontal in its own window, chromeless, instead of inside a normal browser tab. `theme_color: "#10a37f"` (Prefrontal's signature green) tints the OS status bar / title bar on supporting platforms.

**Caveat:** the manifest references `icons/icon-192.png` and `icons/icon-512.png`, but there is no `icons/` directory in the repository at the time of this audit. A real PWA install will likely show a missing/broken icon (or fall back to a generic one) until those files are added. If you're packaging this for distribution, generating and committing those two PNGs is a loose end worth closing.

There is **no service worker** registered anywhere in `index.html` or `app.js` — `manifest.json` alone makes the app *installable*, but without a service worker it won't actually function fully offline if the page itself hasn't been cached by the browser already (i.e., "100% offline" currently refers to *network calls Prefrontal makes while running*, not to loading the app's own files with zero connectivity from a cold start). Adding a service worker with a cache-first strategy for `index.html`/`app.js`/`style.css`/`vendor/*` would be the natural next step for true offline-first PWA behavior.

## Hosting your own instance

Since it's static files, any of these work:

```bash
# Plain Python (no Node needed at all)
python3 -m http.server 8000

# Node's serve (what npm start uses)
npx serve .

# Any static host: just upload index.html, app.js, style.css, manifest.json, vendor/
```

Whichever host you use, the **AI backend (Ollama/llama.cpp) is separate** and must be reachable from wherever the browser tab is running — if you host Prefrontal itself on a public server but point it at `localhost:11434`, that will only work for visitors whose *own* machine has Ollama running locally, since `localhost` in the Settings field resolves relative to the browser, not the web server.

## CI: `.github/workflows`

The repo includes a `.github/workflows` directory (visible in the file listing, contents not audited here) — check it directly on GitHub if you need to know what's automated (likely candidates: npm publish on release tag, or GitHub Pages deployment for the `docs/` landing site). The `docs/` folder itself is a separate, unrelated marketing/landing page for GitHub Pages — it is not part of the chat app and has its own `index.html`/`script.js`/`style.css`.
