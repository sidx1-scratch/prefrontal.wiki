# State & Persistence

## Table of Contents
- [The `state` object](#the-state-object)
- [Three localStorage keys](#three-localstorage-keys)
- [What is and is not persisted](#what-is-and-is-not-persisted)
- [Write points](#write-points)
- [Data lifecycle implications](#data-lifecycle-implications)


## The `state` object

Everything mutable in the client lives in one plain object:

```js
const state = {
  chats: {},
  activeChatId: null,
  isGenerating: false,
  abortController: null,
  settings: {
    serverUrl: 'http://localhost:11434',
    runtime: 'ollama',
    model: 'gemma4:e2b',
    systemPrompt: '...',
    temperature: 0.7,
    numCtx: 8192,
    stream: true,
    autoScroll: true,
    sound: false,
    sendMode: 'enter',
    theme: 'dark',
    apiKey: '',
    personality: 'balanced',
    webSearch: false,
  },
  totalTokens: 0,
  profile: null,
  attachments: [],
};
```

`attachments` is the pending file list for the next user message. It is not a second chat store: `sendMessage()` moves a copy onto `userMsg.attachments`, clears the pending list, and renders the preview bar again.

A chat is stored under a generated ID and has the shape:

```js
{
  id,
  title,
  messages: [
    { id, role: 'user', content, timestamp, attachments? },
    { id, role: 'assistant', content, timestamp, images?, sources? }
  ],
  created,
  updated
}
```

`uid()` combines `Date.now()` with six random base-36 characters. It is adequate for a single-user browser app, but it is not a cryptographic or distributed ID.

## Three localStorage keys

```js
const STORAGE_KEY_CHATS = 'prefrontal_chats';
const STORAGE_KEY_SETTINGS = 'prefrontal_settings';
const STORAGE_KEY_PROFILE = 'prefrontal_profile';
```

Chats, settings, and profile data are each serialized with `JSON.stringify()`. `loadSettings()` merges saved values over the in-memory defaults with `Object.assign`, so new defaults remain available to existing users. The save/load helpers swallow storage errors; quota or privacy-mode failures are not shown as a dedicated error.

Generated image data URLs and attached file data URLs are part of the chat JSON. A single image can therefore make a chat much larger than an ordinary text conversation. Long chats with attachments can hit the browser's roughly 5–10 MB localStorage quota quickly.

## What is and is not persisted

| Data | Persistent? | Notes |
|---|---:|---|
| Chats/messages | Yes | Includes attachment data URLs, generated images, and web sources |
| Settings | Yes | Includes the manually entered API key if one is saved |
| Profile | Yes | Device ID, display name, avatar, creation date |
| Pending attachments | No | Cleared after send or page reload |
| `isGenerating` / abort controller | No | In-flight network work cannot resume after reload |
| Token counter | No | `totalTokens` is runtime-only |

There is no server database, account, synchronization, or encryption. Export/import is the only built-in way to move chats or profiles between browser origins. Any manually entered API key is stored in plaintext in `prefrontal_settings`; server-loaded keys are held in the page's memory and, in the current implementation, returned by `/api/config`. See [Proxy Server & API Keys](Proxy-Server-and-API-Keys).

## Write points

- `sendMessage()` saves after adding the user message, then the request path saves again when generation finishes.
- `sendRequest()` and `sendImageGenerationRequest()` save the completed, stopped, or error assistant message in their `finally` blocks.
- Chat rename/delete and message delete call `saveChats()`.
- Settings save/reset calls `saveSettings()`.
- Profile setup/edit/import calls `saveProfile()`.

Streaming text is updated in the DOM and local variables on every chunk; the app does not write to localStorage per token. The final save occurs after the stream ends or is aborted.

## Data lifecycle implications

Because the client rebuilds messages from stored objects, attachment and image rendering must remain compatible with old messages that have no optional fields. If you extend the message schema, use optional properties and preserve the existing `loadChats()` fallback behavior. For a multi-user or large-media fork, replace localStorage with a structured store and define an explicit retention/deletion policy.
