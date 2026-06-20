# Extending Prefrontal

Practical notes for forking or patching, based on how the current code is actually structured (not how it ideally should be).

First let's define some rules if you ever want to create a PR about these changes:
## Contribution Rule:  
Prefrontal is a zero‑build, zero‑dependency project.
You’re welcome to contribute, but all changes must keep the app lightweight and fully runnable as plain HTML/CSS/JS.
No TypeScript, no frameworks, no bundlers, no compilation — ever.  
The project must remain simple enough that anyone can open the folder and understand it.

## Adding a fourth backend runtime

Today, "runtime" is a string (`'ollama' | 'openai' | 'openrouter'`) checked with `if/else` in four separate places. To add, say, a native Anthropic Messages API runtime, you'd need to touch all four:

1. **`index.html`** — add a new button inside `#runtimeOptions` with `data-runtime="anthropic"`, matching the existing `.shortcut-btn` markup pattern.
2. **`sendRequest()`** — add a branch building the right URL + payload shape (Anthropic's `/v1/messages` uses a different structure: system prompt is a separate top-level field, not a `role: 'system'` message, and the response shape under streaming uses `content_block_delta` events, not `choices[0].delta`).
3. **`checkServer()`** — Anthropic's API has no public "list models" endpoint in the same shape as Ollama/OpenAI; you'd likely need a hardcoded model list instead of dynamic fetching.
4. **The streaming parser inside `sendRequest()`** — add a third branch in the `for (const line of lines)` loop for Anthropic's SSE event format (`event: content_block_delta` / `data: {...}` pairs, distinct from OpenAI's single-line `data: ` format).

### A cleaner refactor (not present in the current code)

If doing this for real, consider replacing the scattered `if/else` chains with a single adapter table:

```js
const RUNTIME_ADAPTERS = {
  ollama: {
    chatUrl: (base) => `${base.replace(/\/$/,'')}/api/chat`,
    modelsUrl: (base) => `${base.replace(/\/$/,'')}/api/tags`,
    buildPayload: (messages, settings) => ({ model: settings.model, messages, stream: settings.stream, options: { temperature: settings.temperature, num_ctx: settings.numCtx } }),
    parseStreamLine: (line, ctx) => { /* NDJSON parsing, return {chunk, done, usage} */ },
    parseModelsResponse: (data) => data.models || [],
  },
  openai: { /* ... */ },
  openrouter: { /* ... */ },
};
```

Then every call site becomes `RUNTIME_ADAPTERS[state.settings.runtime].chatUrl(...)` etc. — one new key added per runtime, zero changes to existing branches. This is the single highest-leverage refactor if you plan to support more than 3 backends.

## Adding a new theme

Themes are a `data-theme` attribute on `<html>`, switched by `applyTheme()`:

```js
function applyTheme(theme) {
  document.documentElement.setAttribute('data-theme', theme);
  $('hlTheme').href = theme === 'light' ? 'vendor/highlight-light.min.css' : 'vendor/highlight-dark.min.css';
}
```

The actual colors live in `style.css` as CSS custom properties scoped per `[data-theme="x"]` selector (look for `--bg`, `--text`, `--accent`, `--surface`, etc.). To add a 5th theme:

1. Add a new `[data-theme="yourtheme"] { --bg: ...; ... }` block in `style.css`, copying the variable set from an existing theme block.
2. Add a new `.theme-btn` in the Settings modal markup (`index.html`) with `data-theme="yourtheme"`.
3. Note `applyTheme()`'s highlight.js CSS swap is binary (`light` vs everything-else-is-dark) — if your new theme should use the *light* code-highlight palette, you'll need to extend that ternary into something keyed on a theme→highlight-variant map instead.

## Adding a new export format

`exportChat(id)` builds a Markdown string manually (string concatenation into an array, then `.join('\n')`) and hands it to the generic `download()` helper. `exportAllChats()` does the same but with `JSON.stringify`. To add, say, a plaintext or HTML export, you'd write a third function following the same shape — build a string, call `download(filename, content)` — there's no shared "exporter" abstraction to plug into, just copy-and-adapt one of the two existing functions.

## Reducing the inline-`onclick` + `window.fn` pattern

If you're refactoring toward stricter CSP (Content Security Policy) or just cleaner code, the architectural blocker is that chat messages are built via `innerHTML` strings with embedded `onclick="someFunction('${id}')"`. Moving to `addEventListener` would require switching `appendMessageEl()` and `renderChatList()` to either (a) build elements via `document.createElement` + explicit listener attachment instead of `innerHTML` strings, or (b) keep `innerHTML` but use **event delegation** — one listener on the parent container (`els.messagesWrapper` or `els.chatList`) that inspects `e.target.closest(...)` to figure out which button/message was clicked, similar to the pattern already used for the runtime/shortcut buttons in `bindEvents()`. Delegation is the smaller change and matches an existing pattern already in the codebase.

## Where to add genuinely new features

- **New per-message actions** (e.g. "pin message," "edit and resend"): add a button to the `msg-actions` template string in `appendMessageEl()`, wire it the same way as `copyMsgContent`/`deleteMessage`/`regenerateFrom` — a `window.yourFunction = function(id) {...}` plus an `onclick="yourFunction('${msg.id}')"` in the template.
- **New settings fields**: add to the `state.settings` default object, add a form element in the Settings modal markup with a matching `els.yourField` entry, read/write it in `openSettings()` (populate) and `saveSettingsFromModal()` (persist) — every existing setting follows this three-touch-point pattern.
- **New chat-level metadata** (e.g. tags, pinned status): extend the chat object shape (`{id, title, messages, created, updated}`) with a new field in `createChat()`, then surface it wherever `renderChatList()` builds each chat item's HTML.
