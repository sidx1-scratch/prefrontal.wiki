# State & Persistence

## The `state` object

Everything mutable in the app lives in one object, declared at the very top of `app.js`:

```js
const state = {
  chats: {},                // { [chatId]: { id, title, messages:[], created, updated } }
  activeChatId: null,
  isGenerating: false,
  abortController: null,    // AbortController for the in-flight fetch, used by the Stop button
  settings: {
    serverUrl:    'http://localhost:11434',
    runtime:      'ollama',  // 'ollama' | 'openai' | 'openrouter'
    model:        'gemma4:e2b',
    systemPrompt: '...',
    temperature:  0.7,
    numCtx:       8192,
    stream:       true,
    autoScroll:   true,
    sound:        false,
    sendMode:     'enter',   // 'enter' | 'shift'
    theme:        'dark',
    apiKey:       '',
    personality:  'balanced',
    webSearch:    false,      // OpenRouter-only: lets the model trigger a DuckDuckGo search via prompt
  },
  totalTokens: 0,
  profile: null,             // { deviceId, displayName, avatar, createdAt }
};
```

Note `state.chats` is a **dictionary keyed by chat ID**, not an array. ID generation is `uid()`:

```js
const uid = () => `${Date.now()}-${Math.random().toString(36).slice(2,8)}`;
```

— a timestamp plus 6 random base-36 characters. Not a UUID, not collision-proof under heavy concurrent use, but good enough for a single-user local app where chats are created one at a time. (Device/profile IDs use a proper UUID v4 generator, `generateUUID()` — see [Profile System](Profile-System).)

## Persistence: three `localStorage` keys

```js
const STORAGE_KEY_CHATS    = 'prefrontal_chats';
const STORAGE_KEY_SETTINGS = 'prefrontal_settings';
const STORAGE_KEY_PROFILE  = 'prefrontal_profile';
```

Each has a matching `save*()` / `load*()` pair, all wrapped in empty `try/catch` blocks (silent failure if storage is full, disabled, or in a private/incognito context that blocks it):

```js
function saveChats() {
  try { localStorage.setItem(STORAGE_KEY_CHATS, JSON.stringify(state.chats)); } catch(e) {}
}
function loadChats() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY_CHATS);
    if (raw) state.chats = JSON.parse(raw);
  } catch(e) { state.chats = {}; }
}
```

Settings load differently — note `Object.assign(state.settings, JSON.parse(raw))` rather than a full replace. This means **new settings fields added in a future version automatically get their default value** for existing users (the in-memory default object is the base, saved values are merged on top), instead of a stored object missing a key causing `undefined` errors.

### What this means practically

- **No server, no sync, no accounts.** Everything is scoped to one browser's `localStorage` for one origin. Clearing browser data, using a different browser, or going incognito = a blank slate.
- **No cross-device sync** exists in the app. The only way to move data between devices is the manual JSON export/import features (`exportAllChats()` → `prefrontal_export.json`, and the separate profile export/import — see [Profile System](Profile-System)).
- **Storage limits** are whatever the browser enforces for `localStorage` on that origin (commonly 5–10MB). Very long conversation histories with many chats could theoretically hit this; there's no quota handling beyond the silent `catch(e) {}` (a write failure is swallowed, not surfaced to the user as an error toast). This is a known rough edge if you're auditing for production hardening.
- **No encryption.** Settings (including any API key you enter for OpenAI-compatible/OpenRouter runtimes) and full chat history sit in plaintext in `localStorage`, readable by any script running on the same origin or via browser devtools. This is consistent with the "100% local, no cloud" design goal, but it does mean local malware/extensions with page access could read it.

## Where state gets written

Almost every mutating function ends with a call to `saveChats()` or `saveSettings()`:

| Action | Function | Saves |
|---|---|---|
| Send a message | `sendMessage()` → `sendRequest()` | `saveChats()` (twice: once on user message, once in the `finally` block after the response) |
| Rename a chat | `renameChat()` | `saveChats()` |
| Delete a chat/message | `deleteChat()`, `deleteMessage()` | `saveChats()` |
| Save settings modal | `saveSettingsFromModal()` | `saveSettings()` |
| Switch personality preset | `applyPersonalityPreset()` | `saveSettings()` |
| Complete profile setup | `showSetupModal()`'s submit handler | `saveProfile()` |

There is no debouncing — every keystroke that triggers a save (e.g. nothing does this directly, since the textarea itself isn't persisted character-by-character) writes synchronously. The heaviest write path is the streaming response, but that only calls `saveChats()` once at the very end, not per-token — the in-progress streamed text lives only in `contentEl.innerHTML` and the local `fullText` variable until the request completes.

See [Message Send Pipeline](Message-Send-Pipeline) for the full read/write trace around a single message round-trip.
