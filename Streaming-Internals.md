# Streaming Internals

This is the densest piece of logic in the codebase: a single `while(true)` loop inside `sendRequest()` that reads raw bytes off the network and turns them into rendered Markdown in real time.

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
  buffer = lines.pop() || '';   // <-- the key trick
  for (const line of lines) { /* parse each complete line */ }
}
```

### Why `buffer = lines.pop()`?

`response.body.getReader()` delivers **arbitrary chunks of bytes**, not aligned to line boundaries. A single `read()` might return half of one JSON line and all of the next several. Splitting on `\n` and then popping the *last* element off the array back into `buffer` is the standard trick for this: the last "line" in any split is either a complete line that happens to align with the chunk boundary, or — more often — an incomplete line that needs more bytes before it can be parsed. By always holding it back and re-prepending it (via `buffer +=`) on the next iteration, no partial line ever gets handed to `JSON.parse`.

`decoder.decode(value, { stream: true })` is also important — the `{ stream: true }` flag tells the `TextDecoder` to hold onto any incomplete multi-byte UTF-8 sequence at the end of a chunk (e.g. an emoji split across two chunks) rather than corrupting it into replacement characters.

## Two wire formats, one loop

Inside the `for (const line of lines)` body, the branch is keyed on `state.settings.runtime` again (see [Backend Adapters](Backend-Adapters) for why this isn't abstracted into a shared interface):

### Ollama: NDJSON

Each non-empty line is a standalone JSON object:

```js
try {
  const data = JSON.parse(tLine);
  if (data.message?.content) {
    fullText += data.message.content;
    contentEl.innerHTML = renderMarkdown(fullText) + '<span class="typing-cursor"></span>';
    if (state.settings.autoScroll) scrollToBottom();
  }
  if (data.done && data.eval_count) {
    state.totalTokens += (data.prompt_eval_count || 0) + (data.eval_count || 0);
    updateTokenCounter();
  }
} catch(pe) { /* silent fail — partial/malformed line, just skip it */ }
```

Ollama's final NDJSON line (`done: true`) carries token-count metadata (`prompt_eval_count`, `eval_count`) used for the running token counter in the top bar.

### OpenAI / OpenRouter: Server-Sent Events (SSE)

```js
if (tLine.startsWith('data: ')) {
  const dataStr = tLine.slice(6).trim();
  if (dataStr === '[DONE]') continue;
  try {
    const data = JSON.parse(dataStr);
    const chunk = data.choices?.[0]?.delta?.content || '';
    if (chunk) {
      fullText += chunk;
      contentEl.innerHTML = renderMarkdown(fullText) + '<span class="typing-cursor"></span>';
      if (state.settings.autoScroll) scrollToBottom();
    }
  } catch(pe) { /* silent fail */ }
}
```

SSE wraps every chunk in a `data: ` prefix and signals completion with a literal `data: [DONE]` line rather than a flag inside the JSON payload — hence the early `continue`. Token usage isn't available per-chunk in the standard OpenAI streaming format, so (unlike Ollama) there's no running token count update during OpenAI/OpenRouter streaming — only the non-streaming branch (`data.usage?.total_tokens`) populates the counter for those runtimes.

## Re-rendering Markdown on every chunk — a deliberate inefficiency

Notice `contentEl.innerHTML = renderMarkdown(fullText)` runs on **every single chunk**, re-parsing the *entire accumulated text* from scratch each time, not just the new delta. For a long response with hundreds of streamed chunks, that's hundreds of full Markdown re-parses. This is simple and correct (Markdown constructs like multi-line code fences or nested lists can't be parsed incrementally without real parser state), but it is the most CPU-expensive hot path in the app. If you're profiling Prefrontal for performance, this is where you'd look first — e.g. throttling the re-render to every N milliseconds or every N characters instead of every chunk, at the cost of slightly choppier-looking streaming.

## Non-streaming path

If `state.settings.stream` is `false`, none of the above runs — it's a single `await response.json()` and a single extraction of the full text (`data.message?.content` for Ollama, `data.choices?.[0]?.message?.content` for OpenAI-shaped responses), rendered once. This is the fallback path and also what's used if a backend doesn't support streaming at all.

## Cancellation

The `AbortController` created in `sendRequest()` is passed as `signal: state.abortController.signal` to `fetch()`. Calling `.abort()` (wired to the Stop button) causes the in-flight `fetch` or the active `reader.read()` to reject with `AbortError`, which is caught by name in the outer `catch` block — see [Message Send Pipeline](Message-Send-Pipeline) for what happens after that.
