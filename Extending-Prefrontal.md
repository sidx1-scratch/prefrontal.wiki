# Extending Prefrontal

## Table of Contents
- [Add an OpenAI-compatible runtime](#add-an-openai-compatible-runtime)
- [Add image-generation support](#add-image-generation-support)
- [Add an attachment format or provider](#add-an-attachment-format-or-provider)
- [Add a new theme](#add-a-new-theme)
- [Add a new message action](#add-a-new-message-action)
- [Add an export format](#add-an-export-format)
- [Test and server changes](#test-and-server-changes)


The current branch remains a zero-frontend-build application: one classic `app.js`, direct HTML/CSS, vendored browser libraries, and a small optional Express launcher. Match that shape before introducing a framework or build system.

## Add an OpenAI-compatible runtime

Start with one `RUNTIMES` entry in `app.js`:

```js
new_provider: {
  label: 'New Provider',
  defaultUrl: 'https://api.example.com/v1',
  openaiApi: true,
  supportsWebSearch: true,
  supportsFileUpload: true,
  requiresKey: true,
  keyEnvName: 'newProviderKey',
  defaultModel: 'provider-model',
}
```

The Settings selector is built dynamically from this table. Add a quick Server URL button in `index.html` only if it improves the common setup path. For a provider that really implements the OpenAI chat and SSE shapes, the existing request, model-list, stream, attachment, and web-search paths can be reused.

Then update `.env.example`, `server.js`'s `/api/config` and startup key list, the README, and this wiki page. If the provider has a native protocol, `openaiApi: true` is not enough: add its payload, model normalization, non-streaming extraction, and streaming parser explicitly.

## Add image-generation support

Image routing is currently based on model-name patterns in `IMAGE_GEN_MODEL_PATTERNS`. Add a pattern only when it will not accidentally classify ordinary chat models. For a provider with an OpenAI-compatible image endpoint, `sendImageGenerationRequest()` already posts to `${base}/images/generations`; providers with another response shape need a runtime-specific branch.

Keep the stored assistant shape (`content`, optional `images`, `timestamp`) compatible with `appendMessageEl()`, and update image-card behavior if the provider returns URLs that cannot be drawn to a canvas because of CORS.

## Add an attachment format or provider

The input pipeline is centralized in §10:

- `readFileAsAttachment()` converts files to `{name, type, dataUrl, base64}`;
- `buildOpenAIContent()` turns images into `image_url` parts and non-images into truncated text blocks;
- `buildOllamaImages()` sends only image base64 through Ollama's `images[]` field;
- `renderUserMessageContent()` controls local history rendering.

Add MIME/size validation in the event handlers if the app will accept untrusted or large files. Remember that attachment data is persisted in localStorage with the chat.

## Add a new theme

Add a `[data-theme="name"]` variable block in `style.css` and a `.theme-btn` in the Settings markup. `applyTheme()` currently uses the light highlight.js CSS for only the `light` theme and the dark file for every other theme.

## Add a new message action

Messages are rebuilt with `innerHTML`, so action buttons use inline `onclick` attributes and functions exposed on `window`. Add the button in `appendMessageEl()`, define a `window.yourFunction`, and update any special placeholder footer in `sendRequest()` or `sendImageGenerationRequest()`.

For stricter CSP, replace these inline handlers with event delegation on `messagesWrapper` and `chatList`; the current render model makes delegation a smaller migration than adding listeners after every rebuild.

## Add an export format

`exportChat()` builds Markdown and `exportAllChats()` serializes all chats as JSON. A new format can follow the same `download(filename, content)` helper. If attachments or generated images need to be included in a text export, decide explicitly whether to embed data URLs, include filenames only, or omit binary data.

## Test and server changes

The branch includes Node helper scripts under `tests/` for starting detached processes, serving static files, waiting for ports/Ollama, and running an Ollama smoke test. They are CI helpers rather than browser unit tests. The default `npm start` path is now the native Node HTTP server (`server.js`); static hosting remains possible but does not provide `/api/config`.

### Code Walkthrough: Adding a New Server Endpoint

Since the server uses native Node HTTP modules (no Express), you must handle URL parsing and routing manually. Here is how you can add a new custom `/api/stats` endpoint.

1. **Locate the Request Router**: Open `server.js` and find the main HTTP server definition:
```js
const server = http.createServer(async (req, res) => {
  const pathname = req.url.split('?')[0];
  // ...
```

2. **Add the Route Handler**: Insert your new logic right before the SPA fallback logic:
```javascript
    if (pathname === '/api/stats' && req.method === 'GET') {
      const stats = { uptime: process.uptime(), version: '1.2.11' };
      sendJson(res, 200, stats, { 'Cache-Control': 'no-cache' });
      return;
    }
```

3. **Utilize Shared Helpers**: The server provides `sendJson(res, statusCode, payload, extraHeaders)` to properly format JSON responses. If you need to read JSON from the request body (e.g., for a POST request), use the `await readJsonBody(req)` helper before routing.

Before changing the server or proxy behavior, remember that the current `/api/proxy` accepts a client-supplied target URL and has no auth or allowlist. Do not expose it to untrusted users without hardening it.
