# Image Generation

## Table of Contents
- [Model detection](#model-detection)
- [Request flow](#request-flow)
- [Rendering and persistence](#rendering-and-persistence)
- [Download and copy](#download-and-copy)
- [Practical limitations](#practical-limitations)


Image generation is a model-name convention, not a separate runtime setting. Before sending a normal chat request, `sendMessage()` checks `state.settings.model` with `isImageGenModel()`.

## Model detection

```js
const IMAGE_GEN_MODEL_PATTERNS = [
  /dall[-_]?e/i, /flux/i, /sdxl/i, /stable[-_]?diff/i,
  /imagen/i, /midjourney/i, /playground/i, /juggernaut/i,
  /dreamshaper/i, /realvis/i, /animagine/i, /waifu/i,
  /latent/i, /diffusion/i,
];
```

If any pattern matches, the message takes the image path. This is intentionally lightweight, but it also means a chat model whose name happens to contain one of these words will be treated as an image model. A fork that needs reliable capability discovery should replace the name heuristic with an explicit model capability field.

## Request flow

`sendMessage()` still stores the user's prompt in the active chat first. It then calls `sendImageGenerationRequest(prompt)` instead of `sendRequest()` when the model matches. The image request is non-streaming:

| Runtime | Endpoint | Request shape |
|---|---|---|
| Ollama | `${base}/api/generate` | `{ model, prompt, stream: false }` |
| OpenAI-compatible runtimes | `${base}/images/generations` | `{ model, prompt, n: 1, response_format: 'b64_json', size: '1024x1024' }` |

OpenAI-compatible responses are read from `data[]`. Each item becomes either a `data:image/png;base64,...` source from `b64_json` or the returned `url`. Ollama returns text in `data.response`; the client searches that text for inline data-URL Markdown images or long PNG/JPEG base64 strings.

The current client sends the request directly to the configured backend. API keys are added to the `Authorization` header for OpenAI-compatible runtimes through `getApiKey()`.

## Rendering and persistence

The assistant placeholder shows a spinner while the single request is pending. On success, the response is split into:

- `assistantMsg.content` — any accompanying text, rendered as Markdown;
- `assistantMsg.images` — image objects containing `src` and `altText`.

Image cards include a preview, an `AI Generated` badge, natural pixel dimensions, a Download button, and a Copy button. The completed assistant message is saved through the normal `saveChats()` path, so generated data URLs remain available after reloading as long as `localStorage` has enough space.

Image assistant bubbles use a purple/indigo avatar and omit the normal copy/regenerate controls. They retain the delete action. Clicking an image opens the lightbox; clicking outside it or its close button dismisses it.

## Download and copy

`downloadGeneratedImage()` draws the image onto a canvas and downloads a PNG with a timestamped filename. `copyGeneratedImage()` does the same canvas conversion and writes an `image/png` `ClipboardItem` to the clipboard.

Both operations are browser APIs and can fail because of clipboard permissions, a blocked cross-origin image URL, or an image that has not finished loading. The UI reports those failures with a toast and recommends downloading when clipboard copy fails.

## Practical limitations

- The image path always requests one 1024×1024 image for OpenAI-compatible APIs; there is no size/count control in Settings.
- Ollama image extraction depends on the model returning a data URL or recognizable base64, not a native structured image field.
- External image URLs may be subject to browser CORS rules when copied or drawn to a canvas.
- Storing full base64 images in `localStorage` can reach browser quota limits quickly. The app silently ignores storage write failures, so a fork intended for many images should use IndexedDB or remote/object storage instead.
