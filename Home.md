# 🧠 Prefrontal Wiki — Code Deep Dive

## Table of Contents
- [Repo layout](#repo-layout)
- [📖 Deep Dive Pages](#-deep-dive-pages)
- [The 30-second mental model](#the-30-second-mental-model)
- [Quick links](#quick-links)


This wiki is for people who want to **take Prefrontal apart**: understand the architecture, trace how a message actually gets from the textbox to a model and back, and know exactly where to cut if you want to fork, extend, or strip it down.

Prefrontal is still intentionally small: **no build step, no framework, no bundler.** The UI is `index.html` + `app.js` (~2,100 lines, vanilla JS) + `style.css` (~1,320 lines) + two vendor libraries (`marked.js` for Markdown, `highlight.js` for code syntax). Everything the user sees still runs in the browser.

What changed on the `features` branch is that `npm start` is no longer a static file server. There is now a small zero-dependency Node process (`server.js`) that serves those files *and* exposes `/api/config` so API keys can live in a `.env` file instead of only in Settings. The chat client still talks to *your* model server (Ollama, llama.cpp, OpenRouter, OpenAI, Groq, or Together AI).

---

## Repo layout

```
prefrontal/
├── index.html              All DOM structure (sidebar, chat area, 4 modals)
├── app.js                  ~2100 lines — entire client logic, single file, no modules
├── style.css               ~1320 lines — CSS variables + theming (4 themes)
├── server.js               Node server: static files + /api/config + unused /api/proxy
├── .env.example            Template for server-side API keys (copy to .env)
├── manifest.json           PWA manifest (installable app metadata)
├── package.json            npm metadata; "start" = node server.js
├── install.sh              Downloads only the runtime-required static files
├── vendor/
│   ├── marked.min.js       Markdown → HTML parser (assistant message rendering)
│   ├── highlight.min.js    Syntax highlighting for code blocks
│   ├── highlight-dark.min.css
│   └── highlight-light.min.css
├── tests/                  CI helpers (smoke, static server, wait-for-port, …)
└── docs/                   GitHub Pages landing site (unrelated to the app itself)
```

One packaging wrinkle is worth calling out: `install.sh` downloads the frontend/static files along with `package.json`, `package-lock.json`, `server.js` and `.env.example`. This makes the downloaded directory fully ready for `npm start` to launch the server without any additional steps.

There is no `src/` directory, no transpiler, no React/Vue — `app.js` is loaded directly by `index.html` as a classic script. This matters if you want to fork it: you can edit `app.js` in place and refresh the browser tab. No `npm run build` exists.

`server.js` *is* a Node process, but it does not compile the frontend. It is a native HTTP file server plus `/api/config` and `/api/proxy` endpoints. You can still open `index.html` via any static host; you just lose the `.env` key-loading path. See [Proxy Server & API Keys](Proxy-Server-and-API-Keys) for the current key-exposure and proxy-safety caveats.

---

## 📖 Deep Dive Pages

| Page | What it covers |
|---|---|
| [Architecture Overview](Architecture-Overview) | How `index.html`, `app.js`, `style.css`, and `server.js` fit together; the render loop |
| [State & Persistence](State-and-Persistence) | The `state` object, attachments, what's in `localStorage`, the 3 storage keys |
| [Message Send Pipeline](Message-Send-Pipeline) | Full trace: keystroke → `sendMessage()` → chat *or* image-gen → DOM update |
| [Backend Adapters (RUNTIMES table)](Backend-Adapters) | The `RUNTIMES` config, `isOpenAIRuntime()`, URL/key resolution, 6 backends |
| [Streaming Internals](Streaming-Internals) | `ReadableStream`, NDJSON vs SSE parsing, the buffer/line-split trick |
| [Image Generation](Image-Generation) | Model-name detection, `/images/generations` vs Ollama `/api/generate`, Canvas download/copy |
| [File Attachments](File-Attachments) | Drag/drop/paste, OpenAI multimodal parts vs Ollama `images[]` |
| [Proxy Server & API Keys](Proxy-Server-and-API-Keys) | `server.js`, `.env`, `/api/config`, the unused `/api/proxy` |
| [Markdown & Code Rendering](Markdown-and-Code-Rendering) | `marked.js` + `highlight.js` pipeline, the regex that injects copy buttons |
| [Settings, Presets & Personas](Settings-Presets-and-Personas) | `PERSONALITY_PRESETS`, runtime buttons, web-search visibility |
| [Profile System](Profile-System) | Device ID generation, avatar/profile modal, import/export |
| [Extending Prefrontal](Extending-Prefrontal) | How to add a new runtime, a new theme, or a new export format |
| [Build, PWA & Deployment](Build-PWA-and-Deployment) | What `npm start` actually does now, `manifest.json`, hosting options |

---

## The 30-second mental model

1. **`state`** (a single in-memory JS object at the top of `app.js`) holds everything: all chats, the active chat ID, settings, and pending `attachments`.
2. **`els`** is a flat lookup table of every DOM element the app touches, built once via `document.getElementById`.
3. There is **no virtual DOM / diffing** — functions like `renderChat()` and `renderChatList()` blow away `innerHTML` and rebuild it from `state` on every change. This is a "re-render everything, cheaply" architecture, not a reactive framework.
4. **Persistence is just `localStorage.setItem(JSON.stringify(...))`** under three keys — `prefrontal_chats`, `prefrontal_settings`, `prefrontal_profile`. There is no IndexedDB, no server-side database.
5. **Network calls** happen in a handful of functions: `loadServerKeys()` (hits `/api/config` on the Express process), `checkServer()` (lists models), `sendRequest()` (chat completions), `sendImageGenerationRequest()` (image models), and `duckDuckGoSearch()` (web search).
6. The runtime field is no longer a pile of `if (runtime === 'openrouter')` strings scattered everywhere. There is a **`RUNTIMES` table** at the top of `app.js`. Almost every call site now asks `isOpenAIRuntime()` or reads `currentRuntime()`. Adding a seventh backend is mostly "add a key to that table." See [Backend Adapters](Backend-Adapters) and [Extending Prefrontal](Extending-Prefrontal).
7. **Web search is prompt-driven DuckDuckGo, on every OpenAI-compatible runtime** (OpenRouter, Groq, OpenAI, Together, llama.cpp) — not Ollama. When the toggle is on, a system-prompt instruction tells the model to ask for a search by replying with `{"search_query": "..."}`; `sendRequest()` detects that, queries DuckDuckGo itself, and feeds the results back. See [Backend Adapters](Backend-Adapters#web-search-openai-compatible-runtimes-only).
8. **Image-generation models are detected by name.** If the current model matches `/dall-e/`, `/flux/`, `/sdxl/`, `/diffusion/`, etc., `sendMessage()` skips the chat path and calls `sendImageGenerationRequest()` instead. See [Image Generation](Image-Generation).
9. **File attachments** (paperclip, drag-and-drop, or paste) ride along on the next user message as `msg.attachments` and are converted to OpenAI multimodal parts or Ollama `images[]` at send time. See [File Attachments](File-Attachments).

Start with [Architecture Overview](Architecture-Overview), then [Message Send Pipeline](Message-Send-Pipeline) — that one function chain is still 80% of the app.

---

## Quick links

- [Main Repository](https://github.com/sidx1-scratch/prefrontal)
- [app.js on GitHub](https://github.com/sidx1-scratch/prefrontal/blob/features/app.js) *(features branch)*
- [Issues](https://github.com/sidx1-scratch/prefrontal/issues)
- [License: GPL-3.0](https://github.com/sidx1-scratch/prefrontal/blob/main/LICENSE)
