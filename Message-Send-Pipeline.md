# Message Send Pipeline

This is the single most important trace in the codebase. Almost every other system (rendering, persistence, streaming, error handling) gets exercised by this one path.

## Step by step

### 1. Keystroke → `handleSend()`

```js
els.userInput.addEventListener('keydown', e => {
  const sendOnEnter = state.settings.sendMode === 'enter';
  const shouldSend = sendOnEnter ? (e.key === 'Enter' && !e.shiftKey) : (e.key === 'Enter' && e.shiftKey);
  if (shouldSend) { e.preventDefault(); handleSend(); }
});
els.sendBtn.addEventListener('click', handleSend);
```

`sendMode` ('enter' vs 'shift') is the only thing that changes which key combo triggers send vs newline — it's read fresh from `state.settings` on every keystroke, so changing it in Settings takes effect immediately with no rebind needed.

```js
function handleSend() {
  const content = els.userInput.value.trim();
  if (!content || state.isGenerating) return;   // guards: empty input, or already streaming
  els.userInput.value = '';
  autoResizeInput();
  sendMessage(content);
}
```

### 2. `sendMessage(content)` — commits the user message

```js
async function sendMessage(content) {
  if (!content.trim() || state.isGenerating) return;
  const chat = state.chats[state.activeChatId];
  if (!chat) return;

  els.welcomeScreen.style.display = 'none';

  const userMsg = { id: uid(), role: 'user', content: content.trim(), timestamp: Date.now() };
  chat.messages.push(userMsg);
  appendMessageEl(userMsg);     // DOM append, not a full re-render
  scrollToBottom();
  playSound(600, 0.08);

  if (chat.messages.filter(m=>m.role==='user').length === 1) {
    autoTitle(state.activeChatId);   // first message becomes the chat title (truncated to 45 chars + …)
    renderChatList();
    els.topbarTitle.textContent = chat.title;
  }

  saveChats();
  updateTokenCounter();
  await sendRequest();
}
```

Key detail: the user's message is pushed to `chat.messages` and **persisted to localStorage before the network request even starts**. If the request fails or the tab closes mid-generation, the user's question is never lost — only the assistant's reply might be incomplete.

### 3. `sendRequest()` — builds the payload, creates the placeholder bubble

This function does three things in sequence: (a) build the outgoing `messages` array, (b) inject a streaming placeholder into the DOM, (c) fire the actual network call.

**(a) Building history for the API:**

```js
const messages = [];
if (state.settings.systemPrompt.trim()) {
  messages.push({ role: 'system', content: state.settings.systemPrompt.trim() });
}
chat.messages.forEach(m => messages.push({ role: m.role, content: m.content }));
```

Note this sends the **entire chat history** every single request — there's no sliding window, no summarization, no token-budget trimming. Context limits are left entirely to the `num_ctx` setting on the Ollama side (or whatever the backend itself enforces). Long conversations will eventually exceed the model's context window with no client-side warning beyond whatever error the backend returns.

**(b) Placeholder assistant message + Stop button:**

An assistant message object with empty `content: ''` is pushed into `chat.messages` immediately, and a corresponding DOM node with a "thinking dots" animation is appended. A floating "Stop" button is also appended, wired to `state.abortController.abort()`. This is why `state.abortController` exists at the top level of `state` — it needs to be reachable from a button's click handler that's defined far away from where the controller is created.

**(c) The fetch call** — see [Backend Adapters](Backend-Adapters) for how the URL/payload differ by runtime, and [Streaming Internals](Streaming-Internals) for the response parsing loop.

### 4. Completion — the `finally` block

Regardless of success, abort, or error, `sendRequest()`'s `finally` block always runs:

```js
finally {
  stopWrapper.remove();               // remove the Stop button
  // rebuild the message's footer (timestamp + copy/regenerate/delete buttons)
  metaEl.innerHTML = `...`;
  state.isGenerating = false;
  setSendingState(false);             // re-enable input, restore send icon
  chat.updated = Date.now();
  saveChats();                        // final persistence of the completed (or partial/error) message
  renderChatList();                   // sidebar timestamp/preview refresh
  scrollToBottom();
}
```

## Error / abort handling

Three outcomes are distinguished in the `catch` block:

| Outcome | Detection | What happens |
|---|---|---|
| User clicked Stop | `err.name === 'AbortError'` | Partial content kept, `\n\n[Generation stopped]` appended, info toast |
| Network/HTTP/parse error | anything else | `formatError(err)` maps raw error text to a friendly message; content set to `[Error: ...]`; status bar turns red; error toast (5s) |
| Success | no exception | Final markdown render, code re-highlighting, success sound, status bar set to "Connected" |

On success, if the runtime is OpenRouter and `state.settings.webSearch` was on, the assistant's first reply may itself be a `{"search_query": "..."}` tool-call rather than the real answer — in which case `sendRequest()` runs a DuckDuckGo search and calls the completion API again with the results, up to two rounds, before treating the final reply as the one to show. Any DuckDuckGo result URLs actually used are rendered as a row of source chips (`renderSourcesHtml()`), and the collected `sources` array is saved onto the assistant message object alongside `content` so it survives a page reload. See [Backend Adapters](Backend-Adapters#web-search-openrouter-only-prompt-driven--not-an-openrouter-plugin) for the full search flow.

`formatError()` is a simple string-matching heuristic, not a typed error system:

```js
function formatError(err) {
  const msg = err.message || String(err);
  if (msg.includes('Failed to fetch') || msg.includes('fetch'))
    return 'Cannot connect to server. Make sure your AI runtime is running on the correct Server URL.';
  if (msg.includes('model') || msg.includes('404'))
    return `Model "${state.settings.model}" not found on server. Try refreshing models.`;
  if (msg.includes('401') || msg.includes('Unauthorized'))
    return 'Authentication failed. Check your API key.';
  return msg;
}
```

If you're debugging a confusing error message, this function is the first place to check — it's pattern-matching on substrings of the JS error/Response text, so an unusual backend error format may fall through to the generic `return msg` branch and show something less helpful.

## Regenerate

`window.regenerateFrom(id)` is a thin wrapper: it finds the assistant message by ID, **truncates `chat.messages` to everything before it** (`slice(0, idx)`), and calls `sendRequest()` again. This means regenerating doesn't edit history in place — it rewinds the conversation array and replays the request, so the old answer is gone (not kept as an alternate branch).
