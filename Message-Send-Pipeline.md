# Message Send Pipeline

## Table of Contents
- [1. Input → `handleSend()`](#1-input--handlesend)
- [2. `sendMessage(content)` commits the user message](#2-sendmessagecontent-commits-the-user-message)
- [3. `sendRequest()` builds history](#3-sendrequest-builds-history)
- [4. One completion request](#4-one-completion-request)
- [5. Web-search loop](#5-web-search-loop)
- [6. Image-generation branch](#6-image-generation-branch)
- [7. Completion and persistence](#7-completion-and-persistence)
- [Error and abort behavior](#error-and-abort-behavior)
- [Regenerate](#regenerate)


This path covers ordinary chat, attachments, web-search follow-ups, and image generation. The browser never sends a message until it has committed the user message to the active chat object.

## 1. Input → `handleSend()`

`bindEvents()` wires the textarea and Send button. The configured `sendMode` decides whether Enter or Shift+Enter sends; the other combination inserts a newline. A send is ignored only when there is no text **and** no pending attachment, or while another generation is active.

The attachment button opens the hidden file input. Files can also arrive through drag-and-drop on the chat area or an image pasted into the textarea. See [File Attachments](File-Attachments).

## 2. `sendMessage(content)` commits the user message

The function:

1. Gets the active chat and hides the welcome screen.
2. Copies `state.attachments` to `msgAttachments` and clears the pending list.
3. Pushes a user message containing trimmed text, optional `attachments`, and a timestamp.
4. Appends the bubble directly, updates the first-message title, and saves the chat.
5. Chooses the request path:

```js
if (isImageGenModel(state.settings.model)) {
  await sendImageGenerationRequest(content.trim());
} else {
  await sendRequest();
}
```

An attachment-only send is allowed by the guard, but image generation currently receives an empty prompt when no text was entered. A fork may want to reject that case or derive a prompt from the file.

## 3. `sendRequest()` builds history

The entire chat history is rebuilt for every request; there is no client-side truncation or summarization. The system prompt is added first. If Web Search is enabled on an OpenAI-compatible runtime, `WEB_SEARCH_INSTRUCTIONS` is appended to that system prompt.

Stored messages are converted according to the selected runtime:

- OpenAI-compatible runtimes use `buildOpenAIContent()`, producing either a string or multimodal content parts.
- Ollama uses a text message plus an optional `images` array containing image base64 values.

Then an empty assistant placeholder is added to the chat and the DOM. A Stop button aborts the shared `AbortController`.

## 4. One completion request

`runOneCompletion(messages)` is a local helper inside `sendRequest()`:

- OpenAI-compatible runtimes post to `${base}/chat/completions` with `model`, `messages`, `stream`, and `temperature`.
- Ollama posts to `${base}/api/chat` with `model`, `messages`, `stream`, and `options.temperature`/`options.num_ctx`.
- A current-runtime API key is added as a Bearer token for OpenAI-compatible requests.

The helper supports both streaming and non-streaming modes. During streaming, it updates the placeholder's content element directly rather than rebuilding the whole chat.

## 5. Web-search loop

For an OpenAI-compatible runtime with the Web Search toggle enabled, the first completion may return only `{"search_query":"..."}`. `extractSearchQuery()` recognizes that shape, `duckDuckGoSearch()` fetches up to six Instant Answer results, and the results are appended to the conversation as a follow-up user message. The model then gets another completion opportunity. The loop allows two search rounds, preventing an instruction-following failure from looping forever.

While the search is running, the placeholder displays a search-status line. The final answer stores the deduplicated result URLs in `assistantMsg.sources`, and `renderSourcesHtml()` displays them as source chips. Search is available for every `RUNTIMES` entry with `supportsWebSearch: true`, not just OpenRouter.

## 6. Image-generation branch

A model name matching `IMAGE_GEN_MODEL_PATTERNS` bypasses `sendRequest()`. `sendImageGenerationRequest()` adds its own assistant placeholder, performs one non-streaming image request, and renders image cards. OpenAI-compatible runtimes use `/images/generations`; Ollama uses `/api/generate` and extracts inline image data from the returned text. See [Image Generation](Image-Generation).

## 7. Completion and persistence

On success, the assistant content is rendered as Markdown. Inline images are extracted into `assistantMsg.images` and removed from the accompanying text. Syntax highlighting runs once more over final code blocks. The normal completion path adds copy, regenerate, and delete actions; image messages use a purple avatar and only keep delete.

The `finally` block always removes Stop, re-enables input, updates the chat timestamp, saves the chat, refreshes the sidebar, and scrolls to the bottom. This happens for successful responses, errors, and user aborts.

## Error and abort behavior

| Outcome | Stored assistant content | User-visible result |
|---|---|---|
| Success | Model text, optional `sources`/`images` | Rendered answer and status `Connected` |
| Stop | Partial text plus `[Generation stopped]` | Stop marker and info toast |
| HTTP/network error | `[Error: ...]` | Friendly error text, red status, error toast |
| Image generation with no image | Returned text or empty state | `No image was returned by the model.` |

`formatError()` is substring-based: fetch failures become connection guidance, model/404 errors become model guidance, and 401/Unauthorized errors become API-key guidance. Unrecognized messages pass through unchanged.

## Regenerate

`window.regenerateFrom(id)` finds the selected assistant message, truncates the active chat before it, re-renders the chat, and calls `sendRequest()` again. It replaces the old answer rather than keeping alternate branches. It does not re-run image generation, so regenerating an image assistant message should be treated as an edge case when extending the UI.
