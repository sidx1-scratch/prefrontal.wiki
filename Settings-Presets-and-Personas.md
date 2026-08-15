# Settings, Presets & Personas

## Table of Contents
- [Personality presets](#personality-presets)
- [Runtime selection](#runtime-selection)
- [Server URL and API key fields](#server-url-and-api-key-fields)
- [Web Search visibility](#web-search-visibility)
- [Reset behavior](#reset-behavior)
- [Extending settings](#extending-settings)


## Personality presets

`PERSONALITY_PRESETS` contains Balanced, Creative, Precise, Developer, and a Custom sentinel. Each real preset sets both a system prompt and temperature. The welcome-screen pills call `applyPersonalityPreset()` without updating the modal; Settings buttons call it with `updateUI: true`, which updates the open slider, badge, and prompt.

Manual edits to the system-prompt textarea compare the text against the preset table. Any non-matching value selects Custom. The same reverse lookup runs again when Settings are saved, so the selected personality is derived from the current prompt rather than treated as an independent source of truth.

Temperature is clamped to `[0, 2]` when saved. `getTempBadgeLabel()` maps ranges to labels such as Deterministic, Precise, Balanced, Creative, Expressive, and Wild; those labels do not alter the payload.

## Runtime selection

The runtime buttons are not hard-coded in `index.html`. `buildRuntimeButtons()` renders them from the `RUNTIMES` table whenever Settings opens. The six current entries are Ollama, Llama.cpp/OpenAI-compatible, OpenRouter, OpenAI, Groq, and Together AI. Selecting one updates the active button, fills its default Server URL, refreshes the URL classification, and changes the Web Search/key-status UI.

Saving Settings reads the active runtime, model, Server URL, prompt, temperature, context window, stream toggle, auto-scroll, sound, keyboard mode, API key, and Web Search toggle into `state.settings`, applies the selected theme, derives the personality, saves to localStorage, and starts a server/model check.

## Server URL and API key fields

The Server URL is user-editable for every runtime, including cloud runtimes and compatible gateways. API keys may be typed manually or selected from the `serverKeys` object loaded through `/api/config`. The current `getApiKey()` implementation prefers the server response over the manually typed key for the active runtime.

The UI describes `.env` keys as server-side, but the current `/api/config` implementation returns their actual values to the browser. See [Proxy Server & API Keys](Proxy-Server-and-API-Keys) before relying on this for shared deployments.

## Web Search visibility

The Web Search group is hidden unless the selected runtime's table entry has `supportsWebSearch: true`. That includes Llama.cpp/OpenAI-compatible, OpenRouter, OpenAI, Groq, and Together AI; it excludes Ollama. The visibility and explanatory hint update immediately when a runtime button or quick-server button is selected.

The stored `webSearch` boolean can remain true while Ollama is selected, but `sendRequest()` also checks `isOpenAIRuntime()`, so it has no effect until an OpenAI-compatible runtime is active. When enabled, the feature appends a prompt instruction that lets the model request DuckDuckGo results with a JSON search query; it does not use provider-native web-search tooling.

## Reset behavior

`resetSettings()` applies a hard-coded default object, saves it, and reopens Settings. The current defaults restore the local Ollama URL/runtime/model, balanced prompt and temperature, 8192 context, streaming, auto-scroll, sound off, Enter-to-send, dark theme, Web Search off, and an empty manual API key. `personality` itself is not in that reset object; opening Settings then derives the visible preset from the restored prompt.

## Extending settings

A new setting normally requires:

1. a default in `state.settings`;
2. a matching DOM element and `els` reference;
3. read/write logic in `openSettings()` and `saveSettingsFromModal()`;
4. reset behavior if it belongs in the factory defaults;
5. documentation of whether it affects persistence, request payloads, or only UI.

The runtime table is the preferred extension point for another OpenAI-compatible provider. Native protocols still need explicit request and response branches.
