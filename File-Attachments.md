# File Attachments

## Table of Contents
- [Capture and preview](#capture-and-preview)
- [OpenAI-compatible payloads](#openai-compatible-payloads)
- [Ollama payloads](#ollama-payloads)
- [Rendering and persistence](#rendering-and-persistence)
- [Extension points and safety](#extension-points-and-safety)


Attachments are transient input state until the next message is sent. The paperclip button opens the hidden `#attachInput`; the same reader is used for files dropped onto the input area or pasted from the clipboard.

## Capture and preview

Each selected `File` is read with `FileReader.readAsDataURL()` and stored in `state.attachments` as:

```js
{
  name: file.name,
  type: file.type,
  dataUrl: 'data:<mime>;base64,<payload>',
  base64: '<payload without the data-URL prefix>'
}
```

The preview bar shows image thumbnails and a document icon for other files. Each chip has a `removeAttachment(index)` action. Sending a message copies the pending array onto the user message as `msg.attachments` and immediately clears the pending preview, so attachments belong to exactly one message.

The file input accepts multiple files and advertises images, text files, PDF, JSON, Markdown, CSV, Python, JavaScript, TypeScript, HTML, CSS, and plain text. The browser's file picker and the code do not enforce a byte-size limit, so large files can consume memory quickly.

## OpenAI-compatible payloads

For OpenAI-shaped runtimes, `buildOpenAIContent(text, attachments)` converts a message into a multimodal content array when attachments exist:

```js
[
  { type: 'image_url', image_url: { url: dataUrl, detail: 'auto' } },
  { type: 'text', text: '[File: notes.txt]\n```\n...\n```' },
  { type: 'text', text: 'User prompt' }
]
```

Images are sent as data URLs. Non-image files are decoded with `atob()` and embedded as a text block, truncated to the first 8,000 decoded characters. The user prompt is appended last. Text-only messages remain a normal string rather than an array, which preserves compatibility with simple OpenAI-compatible servers.

This means the entire image data URL and the extracted document text are placed in the outgoing request. Cloud runtimes therefore receive the attachment directly, subject to their own retention and privacy policies.

## Ollama payloads

For Ollama, `buildOllamaImages(attachments)` filters the stored attachments to images and puts their bare base64 payloads in the message's `images` array:

```js
{
  role: 'user',
  content: 'Describe this image',
  images: ['iVBORw0KGgo...']
}
```

Non-image attachments are displayed in the local user bubble but are **not** included in Ollama's request. This is an important behavioral difference: document support is implemented for OpenAI-compatible content conversion, not for Ollama.

## Rendering and persistence

User message bubbles render attached images as clickable thumbnails and non-image files as named document rows. Clicking an image invokes `openImgLightbox()`. The attachment objects are stored inside the chat message and therefore serialized with `prefrontal_chats` in `localStorage`.

That persistence is convenient for reloads but expensive: an image is stored as a full base64 data URL in both memory and localStorage. Storage quota errors are swallowed by the existing persistence helpers. A production-oriented fork should consider resizing images, storing blobs in IndexedDB, or retaining only metadata in chat history.

## Extension points and safety

- Add another accepted file type in `#attachInput` in `index.html`.
- Change `buildOpenAIContent()` if the target provider has a different multimodal schema.
- Change `buildOllamaImages()` if a backend accepts document inputs.
- Validate MIME types and file sizes before `FileReader` if the app is exposed to untrusted users.
- Treat pasted or dropped content as user-controlled input; the current UI escapes names and text labels, but it still embeds image data URLs into rendered HTML.
