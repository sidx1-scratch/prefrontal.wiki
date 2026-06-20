# Architecture Overview

Prefrontal has zero build tooling. There's no webpack/vite config, no JSX, no `node_modules` requirement at runtime — `npm install` only fetches the local dev server (`serve`) used by `npm start`. The actual app is three static files served as-is.

## The three layers

```
index.html   →  DOM skeleton. Every interactive element has an id (used by `els` in app.js).
style.css    →  CSS variables per theme (--bg, --text, --accent, etc.), data-theme attribute switch.
app.js       →  All behavior. One file, top-to-bottom, no ES modules, no classes — just functions and one `state` object.
```

There's no `<script type="module">` — `app.js` is loaded as a classic script at the end of `<body>`, so every top-level `function` declaration is globally available, and anything Prefrontal needs to call from inline `onclick="..."` HTML attributes is explicitly attached to `window` (e.g. `window.copyCode`, `window.deleteMessage`, `window.regenerateFrom`, `window.copyDeviceId`).

## Why inline `onclick` + `window.fn` instead of `addEventListener`?

Because chat messages and the chat list are **regenerated as HTML strings via `innerHTML`** (see `appendMessageEl()` and `renderChatList()`), any listeners attached the normal way would be destroyed and need re-attaching on every re-render. Wiring action buttons via `onclick="copyMsgContent('${msg.id}')"` baked directly into the template string sidesteps that — the handler travels with the markup. This is a deliberate (if old-school) tradeoff for a framework-free app: simpler than a re-binding step, at the cost of needing global functions on `window`.

Contrast this with persistent, never-rebuilt elements (the settings modal fields, sidebar buttons, textarea) — those *do* use `addEventListener`, wired once in `bindEvents()` at startup.

## The "rebuild from state" render model

There is no diffing. Three functions do almost all UI updates by nuking and rebuilding `innerHTML`:

- `renderChatList()` — rebuilds the entire sidebar chat list from `Object.keys(state.chats)`, sorted by `updated` timestamp, every time a chat is created/renamed/deleted, or the search box changes.
- `renderChat()` — clears `messagesWrapper.innerHTML = ''` and re-appends every message in the active chat via `appendMessageEl()`.
- `appendMessageEl(msg)` — builds one message bubble's HTML from a message object (`{id, role, content, timestamp}`).

This is intentionally simple and is fine at chat-app scale (hundreds of messages, not thousands) — but it's the first thing to optimize if you fork this for very long conversations (e.g. switch to incremental DOM patching instead of full rebuilds for `renderChatList`).

## The one exception: streaming

During token-by-token generation, Prefrontal does **not** call `renderChat()` repeatedly (that would be wasteful and would lose scroll position/animations). Instead `sendRequest()` grabs a single reference to the assistant message's content `<div>` (`contentEl`) once, and mutates `contentEl.innerHTML` directly on every chunk as text streams in. The full re-render only happens once, after the response finishes, via `renderChatList()` updating the sidebar's timestamp/preview. See [Streaming Internals](Streaming-Internals).

## DOM reference table: `els`

Near the top of `app.js`, every element the app will ever touch is looked up once:

```js
const $ = id => document.getElementById(id);
const els = {
  sidebar: $('sidebar'),
  newChatBtn: $('newChatBtn'),
  chatList: $('chatList'),
  ...
  // ~70 entries total
};
```

This is the closest thing Prefrontal has to a "component registry." If you add a new UI element, the pattern is: add an `id` in `index.html`, add a matching key to `els`, then reference `els.yourKey` everywhere instead of calling `document.getElementById` again.

## Startup sequence

`DOMContentLoaded` fires `init()`, `bindProfileEvents()`, then `initProfile()`, in that order:

```js
document.addEventListener('DOMContentLoaded', () => {
  init();              // load settings/chats from localStorage, render, bind all events, check server
  bindProfileEvents();  // wire profile modal buttons
  initProfile();        // generate device ID + show setup modal if first run
});
```

`init()` itself:
1. `loadSettings()` / `loadChats()` — pull from `localStorage`, merge over in-memory defaults via `Object.assign`
2. `applyTheme(state.settings.theme)` — sets `data-theme` attribute on `<html>`, swaps the highlight.js CSS file
3. Ensures at least one chat exists (creates one if `state.chats` is empty)
4. `renderChatList()`, `renderChat()` — first paint
5. `bindEvents()` — attaches every persistent event listener (buttons, sliders, keyboard shortcuts)
6. `checkServer()` — fires a network call to your configured backend to populate the connection status dot and model count
7. Focuses the input textarea after 100ms

See [State & Persistence](State-and-Persistence) for what `loadSettings`/`loadChats` actually restore, and [Message Send Pipeline](Message-Send-Pipeline) for what happens after you hit Enter.
