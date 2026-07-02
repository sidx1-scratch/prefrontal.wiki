# Backend Adapters (Ollama / OpenAI-compatible / OpenRouter)

Prefrontal supports three "runtimes," stored as a plain string at `state.settings.runtime`: `'ollama'`, `'openai'` (used for any OpenAI-compatible server, which includes llama.cpp's `llama-server`), and `'openrouter'`. There is no adapter/strategy class — every function that talks to the network has its own inline `if/else` keyed on this string. Three places implement this branching: `sendRequest()`, `checkServer()`, and the streaming parser inside `sendRequest()`.

## Endpoint construction (`sendRequest()`)

```js
if (state.settings.runtime === 'openai' || state.settings.runtime === 'openrouter') {
  if (state.settings.runtime === 'openrouter') {
    url = 'https://openrouter.ai/api/v1/chat/completions';     // hardcoded, ignores serverUrl
  } else {
    url = `${state.settings.serverUrl.replace(/\/$/, '')}/v1/chat/completions`;
  }
  payload = {
    model: state.settings.model,
    messages,
    stream: state.settings.stream,
    temperature: state.settings.temperature,
  };
} else {
  // ollama
  url = `${state.settings.serverUrl.replace(/\/$/, '')}/api/chat`;
  payload = {
    model: state.settings.model,
    messages,
    stream: state.settings.stream,
    options: {
      temperature: state.settings.temperature,
      num_ctx: state.settings.numCtx,
    },
  };
}
```

Key differences between the two payload shapes:

| | Ollama (`/api/chat`) | OpenAI-compatible (`/v1/chat/completions`) |
|---|---|---|
| Temperature location | nested under `options.temperature` | top-level `temperature` |
| Context window | `options.num_ctx` (Ollama-specific) | not sent — llama.cpp's context size is set at server launch via `-c`, not per-request |
| Auth header | none | `Authorization: Bearer <apiKey>` if `apiKey` is set |

**OpenRouter is just the OpenAI shape with a hardcoded URL.** It ignores whatever is in `state.settings.serverUrl` entirely — the Server URL field in Settings becomes cosmetic once OpenRouter is selected as the runtime. This is the one runtime that genuinely leaves the local machine (by design — OpenRouter is a hosted, multi-provider API), so it's the one configuration where "100% offline" no longer applies.

## Auth header

```js
const headers = { 'Content-Type': 'application/json' };
if (state.settings.apiKey && (state.settings.runtime === 'openai' || state.settings.runtime === 'openrouter')) {
  headers['Authorization'] = `Bearer ${state.settings.apiKey}`;
}
```

Ollama gets no auth header under any circumstance — there's no code path for Ollama API keys (Ollama itself doesn't require one for local use, though if you proxy it behind something that does, you'd need to fork this).

## Health check / model listing (`checkServer()`)

Run on startup and whenever Settings is opened (`fetchAndShowModels()`). Each runtime has a different "list models" endpoint and a different JSON shape to normalize into `{name}` objects:

```js
if (runtime === 'openrouter')      url = 'https://openrouter.ai/api/v1/models';
else if (runtime === 'openai')     url = `${serverUrl}/v1/models`;
else /* ollama */                  url = `${serverUrl}/api/tags`;
```

```js
if (runtime === 'openrouter') models = data.data?.map(m => ({ name: m.id })).slice(0, 50);
else if (runtime === 'openai') models = data.data?.map(m => ({ name: m.id || m.name }));
else /* ollama */              models = data.models || [];
```

OpenRouter's model list is truncated to the first 50 — there are hundreds of models on OpenRouter, and rendering all of them as clickable chips in the Settings modal would be unwieldy.

The request has an 8-second timeout via `AbortSignal.timeout(8000)`. A failure here doesn't block chat — it just leaves the status dot red and the model-picker empty; you can still type a model name manually into the model input field.

## Streaming response parsing — the third branch point

The two protocols use genuinely different wire formats, so the *parsing* logic, not just the URL, differs. This is covered in detail in [Streaming Internals](Streaming-Internals), but the short version:

- **Ollama** streams newline-delimited JSON objects (NDJSON) — each line is a complete, independent JSON object like `{"message":{"content":"Hel"},"done":false}`.
- **OpenAI/OpenRouter** stream Server-Sent Events (SSE) — each line is prefixed `data: ` followed by a JSON chunk, terminated by a literal `data: [DONE]` line.

## Web search (OpenRouter only, prompt-driven — not an OpenRouter plugin)

It's worth being explicit about what this feature is *not*: it does not use OpenRouter's built-in `web` search plugin, and it doesn't add anything to the request payload at all. Instead, `sendRequest()` implements tool-calling entirely itself, on top of a completion API that has no native tool-calling wired up here:

1. **Instruction injection.** When `state.settings.runtime === 'openrouter' && state.settings.webSearch`, `sendRequest()` appends a constant, `WEB_SEARCH_INSTRUCTIONS`, to the system prompt before building `messages`. It tells the model that if it wants to search, it should reply with *only* `{"search_query": "..."}` — no other text — and that results will come back in a follow-up message.
2. **Detection.** The actual network call (URL/payload construction, streaming vs. non-streaming parsing) is factored into a local helper, `runOneCompletion(msgsForThisCall)`, so it can be called more than once per user message. After it resolves, `extractSearchQuery(fullText)` tries to parse the reply as that exact JSON shape (tolerating an accidental ``` code fence, since not every model obeys "no markdown fences" perfectly). If the reply is a real answer instead, this returns `null` and the loop below stops immediately — normal replies never touch DuckDuckGo.
3. **Execution.** If a query was extracted, Prefrontal itself calls `duckDuckGoSearch(query)`, which hits `https://api.duckduckgo.com/?q=...&format=json` — DuckDuckGo's free, keyless Instant Answer API — directly from the browser (no backend, consistent with the rest of the app). It pulls `AbstractText`/`AbstractURL` and walks `RelatedTopics` (including nested `Topics` groups) into a flat list of `{title, url, snippet}`, capped at 6.
4. **Follow-up.** `formatSearchResultsForModel(query, results)` turns those into a `role: 'user'` message appended after the model's own JSON request, explicitly instructed not to search again, and `runOneCompletion()` is called a second time with this extended `messages` array. Whatever comes back this time is treated as the real answer (unless it's *also* a search request — a `maxSearches = 2` cap in the `for` loop in `sendRequest()` stops a stubborn model from looping forever).
5. **Citations.** URLs from any DuckDuckGo results actually used are collected into `sources` (via `mergeSources()`, deduped by URL) and rendered as clickable chips under the final reply by `renderSourcesHtml()` — same as before, but now the citations are Prefrontal's own DuckDuckGo results rather than provider-supplied annotations.

While a search round is in flight, `contentEl` shows a `"🔎 Searching the web for “…”…"` status line (`.search-status` in `style.css`) instead of the model's real reply — and while `runOneCompletion()` is still streaming the JSON request itself, `renderLive()` deliberately shows thinking-dots instead of the raw `{"search_query":...}` text, so the user never sees the tool-call JSON flash on screen.

The `webSearch` toggle lives in Settings but is hidden (`display:none`) unless the selected runtime is `'openrouter'` — `updateWebSearchVisibility(runtime)` flips it on/off both when Settings opens and live as you switch the runtime buttons inside the modal. Ollama and llama.cpp have no equivalent, since neither can reach the internet from Prefrontal's side, and the instruction is never injected for them regardless of the toggle's stored value.

One consequence of this being prompt-based rather than a real tool-calling API: it depends on the model actually following the instruction. Capable instruction-tuned models do this reliably; very small or heavily-quantized free models occasionally answer directly instead of emitting the JSON, in which case web search silently doesn't trigger for that turn — there's no error, the model just answers from its own knowledge.

## Why this matters if you're forking

If you want to add a fourth backend (say, Anthropic's native Messages API, or a different local runtime), you currently have to touch **four separate locations** in `app.js`:

1. The runtime selector buttons/markup in `index.html` (`#runtimeOptions`)
2. URL + payload construction in `sendRequest()`
3. The model-listing branch in `checkServer()`
4. The stream-parsing branch inside `sendRequest()`'s `while(true)` reader loop

See [Extending Prefrontal](Extending-Prefrontal) for a suggested refactor into a single adapter object/table instead of four scattered `if/else` chains.
