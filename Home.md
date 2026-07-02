# 🧠 Prefrontal Wiki — Code Deep Dive

This wiki is for people who want to **take Prefrontal apart**: understand the architecture, trace how a message actually gets from the textbox to a model and back, and know exactly where to cut if you want to fork, extend, or strip it down.

Prefrontal is intentionally small: **no build step, no framework, no bundler.** It's `index.html` + `app.js` (~1,490 lines, vanilla JS) + `style.css` (~980 lines) + two vendor libraries (`marked.js` for Markdown, `highlight.js` for code syntax). Everything runs in the browser. There is no backend of its own — it's a client that talks to *your* model server (Ollama, llama.cpp, or OpenRouter).

---

## Repo layout

```
prefrontal/
├── index.html              All DOM structure (sidebar, chat area, 4 modals)
├── app.js                  ~1430 lines — entire app logic, single file, no modules
├── style.css                ~960 lines — CSS variables + theming (4 themes)
├── manifest.json           PWA manifest (installable app metadata)
├── package.json            npm metadata; "start" = npx serve . (static file server only)
├── vendor/
│   ├── marked.min.js       Markdown → HTML parser (assistant message rendering)
│   ├── highlight.min.js    Syntax highlighting for code blocks
│   ├── highlight-dark.min.css
│   └── highlight-light.min.css
└── docs/                   GitHub Pages landing site (unrelated to the app itself)
```

There is no `src/` directory, no transpiler, no React/Vue — `app.js` is loaded directly by `index.html` as a classic script. This matters if you want to fork it: you can edit `app.js` in place and refresh the browser tab. No `npm run build` exists.

---

## 📖 Deep Dive Pages

| Page | What it covers |
|---|---|
| [Architecture Overview](Architecture-Overview) | How `index.html`, `app.js`, and `style.css` fit together; the render loop |
| [State & Persistence](State-and-Persistence) | The `state` object, what's in `localStorage`, the 3 storage keys |
| [Message Send Pipeline](Message-Send-Pipeline) | Full trace: keystroke → `sendMessage()` → `sendRequest()` → DOM update |
| [Backend Adapters (Ollama / OpenAI / OpenRouter)](Backend-Adapters) | How one function builds 3 different request/response shapes |
| [Streaming Internals](Streaming-Internals) | `ReadableStream`, NDJSON vs SSE parsing, the buffer/line-split trick |
| [Markdown & Code Rendering](Markdown-and-Code-Rendering) | `marked.js` + `highlight.js` pipeline, the regex that injects copy buttons |
| [Settings, Presets & Personas](Settings-Presets-and-Personas) | `PERSONALITY_PRESETS`, preset-vs-custom detection logic |
| [Profile System](Profile-System) | Device ID generation, avatar/profile modal, import/export |
| [Extending Prefrontal](Extending-Prefrontal) | How to add a new runtime, a new theme, or a new export format |
| [Build, PWA & Deployment](Build-PWA-and-Deployment) | What `npm start` actually does, manifest.json, hosting options |
| [How to Upload / Edit Wiki Pages](How-to-Upload-Wiki-Pages) | Maintaining this wiki |

---

## The 30-second mental model

1. **`state`** (a single in-memory JS object at the top of `app.js`) holds everything: all chats, the active chat ID, and settings.
2. **`els`** is a flat lookup table of every DOM element the app touches, built once via `document.getElementById`.
3. There is **no virtual DOM / diffing** — functions like `renderChat()` and `renderChatList()` blow away `innerHTML` and rebuild it from `state` on every change. This is a "re-render everything, cheaply" architecture, not a reactive framework.
4. **Persistence is just `localStorage.setItem(JSON.stringify(...))`** under three keys — `prefrontal_chats`, `prefrontal_settings`, `prefrontal_profile`. There is no IndexedDB, no server-side database.
5. **Network calls** happen in exactly two functions: `checkServer()` (pings the backend to list models) and `sendRequest()` (does the actual chat completion call, streaming or not).
6. The runtime field (`ollama` / `openai` / `openrouter`) is a **branch variable**, not a plugin interface — `sendRequest()`, `checkServer()`, and the streaming parser all contain `if/else` blocks keyed on `state.settings.runtime`. See [Extending Prefrontal](Extending-Prefrontal) if you want to turn this into a real adapter pattern.
7. **Web search is OpenRouter-only, and it's not an OpenRouter feature — Prefrontal built it.** When `runtime === 'openrouter'` and the `webSearch` toggle is on, a system-prompt instruction tells the model to ask for a search by replying with `{"search_query": "..."}`; `sendRequest()` detects that, queries DuckDuckGo's free API itself, and feeds the results back for a real answer. Citations render as source chips under the reply. See [Backend Adapters](Backend-Adapters#web-search-openrouter-only-prompt-driven--not-an-openrouter-plugin).

Start with [Architecture Overview](Architecture-Overview), then [Message Send Pipeline](Message-Send-Pipeline) — that one function chain is 80% of the app.

---

## Quick links

- [Main Repository](https://github.com/sidx1-scratch/prefrontal)
- [app.js on GitHub](https://github.com/sidx1-scratch/prefrontal/blob/main/app.js)
- [Issues](https://github.com/sidx1-scratch/prefrontal/issues)
- [License: GPL-3.0](https://github.com/sidx1-scratch/prefrontal/blob/main/LICENSE)
