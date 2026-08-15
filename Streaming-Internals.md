# Streaming Internals

## Table of Contents
- [The reader loop](#the-reader-loop)
- [Ollama NDJSON](#ollama-ndjson)
- [OpenAI-compatible SSE](#openai-compatible-sse)
- [Live rendering](#live-rendering)
- [Non-streaming mode](#non-streaming-mode)
- [Completion, inline images, and sources](#completion-inline-images-and-sources)
- [Cancellation](#cancellation)


Streaming lives inside `runOneCompletion()`, a local helper used by `sendRequest()`. The helper reads the response body, extracts text, and updates one assistant content element without rebuilding the entire chat on every token.

## The reader loop

```js
const reader = response.body.getReader();
const decoder = new TextDecoder();
let buffer = '';

while (true) {
  const { done, value } = await reader.read();
  if (done) break;
  buffer += decoder.decode(value, { stream: true });
  const lines = buffer.split('\n');
  buffer = lines.pop() || '';
  for (const line of lines) {
    // parse complete lines only
  }
}
```

Network chunks are arbitrary byte ranges, not message or line boundaries. Keeping the final split fragment in `buffer` prevents partial JSON from reaching `JSON.parse()`. The streaming `TextDecoder` option also protects multibyte UTF-8 characters split across chunks.

## Ollama NDJSON

For Ollama, every complete non-empty line is parsed as one JSON object:

```js
const data = JSON.parse(tLine);
if (data.message?.content) {
  text += data.message.content;
  renderLive();
}
if (data.done && data.eval_count) {
  state.totalTokens += (data.prompt_eval_count || 0) + data.eval_count;
}
```

Text is in `message.content`. The final object can include prompt and evaluation counts used by the token counter.

## OpenAI-compatible SSE

Llama.cpp, OpenRouter, OpenAI, Groq, and Together AI all use the OpenAI-shaped branch when their runtime entry has `openaiApi: true`:

```js
if (tLine.startsWith('data: ')) {
  const dataStr = tLine.slice(6).trim();
  if (dataStr === '[DONE]') continue;
  const data = JSON.parse(dataStr);
  const chunk = data.choices?.[0]?.delta?.content || '';
  text += chunk;
  renderLive();
}
```

The standard streaming response does not provide a running token total in the ordinary chunks, so OpenAI-shaped token usage is counted only in the non-streaming response path when `data.usage.total_tokens` is present.

## Live rendering

`renderLive()` runs after each content chunk:

```js
contentEl.innerHTML = renderMarkdown(text) + '<span class="typing-cursor"></span>';
```

This reparses the full accumulated Markdown each time. It is simple and keeps incomplete code fences/lists understandable, but it is the main CPU hot path for long responses. A performance-oriented fork could throttle renders without changing the wire parser.

When Web Search is enabled, a first response that currently starts with `{` is replaced by thinking dots so the model's JSON search request does not flash as visible text. Once the complete text parses as a search request, the outer `sendRequest()` loop displays a search-status message while DuckDuckGo is queried and then calls the same streaming helper again with the results.

## Non-streaming mode

When `state.settings.stream` is false, `runOneCompletion()` calls `response.json()` once:

- OpenAI-compatible: `data.choices[0].message.content`, with optional `data.usage.total_tokens`;
- Ollama: `data.message.content`, with optional evaluation counts.

The result still goes through `renderLive()` and the same final persistence path. Image generation is separate and never uses this chat stream; it waits for one JSON response.

## Completion, inline images, and sources

After the search loop ends, the final text is inspected for inline image data. If images are found, they become `assistantMsg.images` and image cards; otherwise the text and any `sources` are saved normally. Final code blocks are re-highlighted with `hljs.highlightElement()`.

## Cancellation

`state.abortController` is passed to every fetch. The Stop button calls `.abort()`, causing the fetch or reader to reject with `AbortError`. The outer catch keeps the partial text, adds a generation-stopped marker, and the `finally` block saves that partial assistant message and restores the input controls.
