# Backend Adapters & Runtime Table

## Table of Contents
- [Supported runtimes](#supported-runtimes)
- [URL and key resolution](#url-and-key-resolution)
- [Chat request shapes](#chat-request-shapes)
- [Model listing](#model-listing)
- [Streaming formats](#streaming-formats)
- [Web search: OpenAI-compatible runtimes only](#web-search-openai-compatible-runtimes-only)
- [Adding a runtime](#adding-a-runtime)


Prefrontal uses a plain `RUNTIMES` object rather than classes or imported adapter modules. The selected key is stored in `state.settings.runtime`; helper functions such as `currentRuntime()`, `isOpenAIRuntime()`, `getApiBaseUrl()`, and `getApiKey()` centralize most of the runtime decisions.

## Supported runtimes

| Key | Label | Default base URL | API shape | Web search | Files/images |
|---|---|---|---|---|---|
| `ollama` | Ollama | `http://localhost:11434` | Ollama `/api/chat` | No | Images via `images[]` |
| `openai` | Llama.cpp / OpenAI-compatible | `http://localhost:8080/v1` | OpenAI `/chat/completions` | Yes | Yes |
| `openrouter` | OpenRouter | `https://openrouter.ai/api/v1` | OpenAI-compatible | Yes | Yes |
| `openai_direct` | OpenAI | `https://api.openai.com/v1` | OpenAI-compatible | Yes | Yes |
| `groq` | Groq | `https://api.groq.com/openai/v1` | OpenAI-compatible | Yes | Yes |
| `together` | Together AI | `https://api.together.xyz/v1` | OpenAI-compatible | Yes | Yes |

Each entry also declares a display label, whether a key is required, the matching server environment-variable name, and a default model. Settings builds the runtime buttons dynamically from this table, so adding a provider starts with adding one object rather than editing a fixed list of buttons in HTML.

## URL and key resolution

`getApiBaseUrl()` uses the saved `state.settings.serverUrl` when present, otherwise the runtime's default URL. The URL is normalized with `replace(/\/$/, '')` before endpoint paths are appended. This means users can override even a cloud provider's default URL, which is useful for compatible gateways but also puts responsibility for the target origin on the user.

`getApiKey()` first looks up the current runtime's `keyEnvName` in the `serverKeys` object loaded from `/api/config`, then falls back to the API key entered in Settings. OpenAI-compatible requests add `Authorization: Bearer <key>` when a key is available. Ollama requests do not add an authorization header.

The current browser client calls provider URLs directly. See [Proxy Server & API Keys](Proxy-Server-and-API-Keys) for the important caveat that `/api/config` currently returns key values and `/api/proxy` is not wired into this path.

## Chat request shapes

For OpenAI-compatible runtimes, `sendRequest()` calls:

```text
${baseUrl}/chat/completions
```

with a payload containing `model`, `messages`, `stream`, and `temperature`. Text-only messages use a string `content`; messages with attachments use OpenAI-style content parts.

For Ollama, it calls:

```text
${baseUrl}/api/chat
```

with `model`, `messages`, `stream`, and:

```js
options: {
  temperature: state.settings.temperature,
  num_ctx: state.settings.numCtx,
}
```

Ollama messages can include an `images` array containing bare base64 image data. See [File Attachments](File-Attachments).

## Model listing

`checkServer()` and the Refresh button normalize each backend's model endpoint into the model picker:

- Ollama: `${base}/api/tags`, reading `data.models`.
- Every OpenAI-compatible runtime: `${base}/models`, reading `data.data` and each model's `id` or `name`.

The request uses an eight-second timeout. A failed health check only marks the status as disconnected and leaves the model picker empty; it does not prevent a user from typing a model name manually.

## Streaming formats

`isOpenAIRuntime()` selects the parser as well as the request shape:

- Ollama returns newline-delimited JSON, with text in `message.content` and token counts on the final `done` object.
- OpenAI-compatible servers return SSE lines such as `data: {"choices":[...]}` followed by `data: [DONE]`; text is read from `choices[0].delta.content`.

The parser is shared by ordinary chat and web-search follow-up calls through the local `runOneCompletion()` helper. See [Streaming Internals](Streaming-Internals).

## Web search: OpenAI-compatible runtimes only

Web search is a Prefrontal feature, not an OpenRouter plugin. When the selected runtime is OpenAI-compatible and `state.settings.webSearch` is enabled, `sendRequest()` appends `WEB_SEARCH_INSTRUCTIONS` to the system prompt. The model can request a search by returning only:

```json
{"search_query":"current search terms"}
```

`extractSearchQuery()` detects that response, `duckDuckGoSearch()` calls DuckDuckGo's keyless Instant Answer endpoint from the browser, and `formatSearchResultsForModel()` sends the results back as a follow-up user message. The loop allows up to two search rounds. Result URLs are deduplicated into `sources` and rendered as source chips under the final answer.

The toggle is shown only for runtimes whose table entry has `supportsWebSearch: true`. Ollama is excluded because the feature is implemented in the browser and is not enabled for that runtime. Prompt-driven search depends on model instruction-following; a model can ignore the request and answer without searching.

## Adding a runtime

To add a provider:

1. Add a `RUNTIMES` entry with its URL, API shape, key environment name, and capabilities.
2. Confirm it really speaks the OpenAI-compatible request and SSE response shape before setting `openaiApi: true`.
3. Add any provider-specific model normalization or payload/response parsing if it does not.
4. Add a quick URL button only if the provider deserves a shortcut in Settings.
5. Update the documentation and `.env.example` if it needs a key.

The table removes most scattered runtime-name checks, but it is not a full plugin interface: native protocols still require explicit changes in `sendRequest()`, `checkServer()`, or the UI.
