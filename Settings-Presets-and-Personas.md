# Settings, Presets & Personas

## The preset table

```js
const PERSONALITY_PRESETS = {
  balanced:  { name: 'Balanced',  temperature: 0.7, systemPrompt: '...' },
  creative:  { name: 'Creative',  temperature: 1.1, systemPrompt: '...' },
  precise:   { name: 'Precise',   temperature: 0.2, systemPrompt: '...' },
  developer: { name: 'Developer', temperature: 0.3, systemPrompt: '...' },
  custom:    { name: 'Custom',    temperature: null, systemPrompt: null },
};
```

Each non-`custom` preset bundles **two settings at once** — temperature and system prompt — that get applied together. `custom` is special: it's a sentinel, not a real preset (its `temperature`/`systemPrompt` are `null` and are never actually read/applied — `applyPersonalityPreset()` returns early if `preset === 'custom'`).

## Applying a preset

```js
function applyPersonalityPreset(preset, { updateUI = false } = {}) {
  const p = PERSONALITY_PRESETS[preset];
  if (!p || preset === 'custom') return;
  state.settings.personality  = preset;
  state.settings.temperature  = p.temperature;
  state.settings.systemPrompt = p.systemPrompt;
  if (updateUI) {
    // push values into the Settings modal's slider/textarea/badge if it's open
    els.tempSlider.value = p.temperature;
    els.tempDisplay.textContent = p.temperature.toFixed(2);
    els.tempBadge.textContent = getTempBadgeLabel(p.temperature);
    els.systemPrompt.value = p.systemPrompt;
    syncPersonalityUI(preset);
  }
  saveSettings();
}
```

This single function is called from **two different UI contexts** with different `updateUI` values:

- **Welcome-screen personality pills** (`#welcomePersonalityBar`) call it with `updateUI: false` — the setting changes silently in the background (since the Settings modal isn't open, there's nothing to push values into), and a toast confirms the switch instead.
- **Settings-modal preset buttons** (`#personalityPresets .personality-preset-btn`) call it with `updateUI: true` — the modal's own slider, textarea, and badge are updated live so the user sees the new values reflected before saving.

## Detecting "custom" — reverse lookup by value, not by selection

There's no explicit "I clicked Custom" action. Instead, **any time the system prompt textarea is hand-edited**, an input listener checks whether the new value still matches *any* preset's stored prompt:

```js
els.systemPrompt.addEventListener('input', () => {
  const matches = Object.entries(PERSONALITY_PRESETS).some(
    ([key, p]) => key !== 'custom' && p.systemPrompt === els.systemPrompt.value
  );
  if (!matches) {
    state.settings.personality = 'custom';
    syncPersonalityUI('custom');
  }
});
```

The same reverse-lookup happens again at save time in `saveSettingsFromModal()`:

```js
const matchedPreset = Object.entries(PERSONALITY_PRESETS).find(
  ([key, p]) => key !== 'custom' && p.systemPrompt === state.settings.systemPrompt
);
state.settings.personality = matchedPreset ? matchedPreset[0] : 'custom';
```

So "which personality is active" is **derived from the current system prompt string**, not stored as an independent choice that could drift out of sync. If a user types a system prompt that happens to be byte-for-byte identical to, say, the Precise preset's prompt, the app will treat it *as* Precise (highlighting that pill/button) — there's no separate flag distinguishing "I clicked the Precise button" from "I coincidentally typed the same text."

## Temperature badge labels

`getTempBadgeLabel()` is a pure function mapping a float to a human label, used both for the preset table's implied range and for live feedback as the user drags the slider:

```js
function getTempBadgeLabel(val) {
  const v = parseFloat(val);
  if (v <= 0.1) return 'Deterministic';
  if (v <= 0.4) return 'Precise';
  if (v <= 0.8) return 'Balanced';
  if (v <= 1.2) return 'Creative';
  if (v <= 1.6) return 'Expressive';
  return 'Wild';
}
```

This is purely cosmetic — it has no effect on the actual API payload, which always sends the raw float value.

## Settings save/reset flow

`saveSettingsFromModal()` (triggered by the Save button) does **all** of the following in one pass: reads every form field back into `state.settings`, clamps temperature to `[0, 2]`, applies the active theme button immediately (`applyTheme()`), determines `sendMode` and `runtime` from whichever button has the `.active` class, re-derives `personality` via the reverse lookup above, persists via `saveSettings()`, re-checks the server (`checkServer()`), and shows a confirmation toast with the saved temperature value baked into the message string.

`resetSettings()` is a hardcoded defaults object (duplicated from, but not literally referencing, the initial `state.settings` shape) — `Object.assign`'d over current settings, saved, and the Settings modal is immediately reopened via `openSettings()` to show the reset values. Note the reset defaults object does **not** include `apiKey`, `personality`, or a couple of other fields — those are left untouched by a reset, which is likely intentional (don't wipe a saved API key just because someone clicked "reset to defaults" for theme/temperature/etc.) but is a detail worth knowing if you expect Reset to be a full factory-reset. `webSearch` **is** included in the reset defaults (set back to `false`), grouped with the other simple UI toggles like `autoScroll` and `sound`.

## Web Search toggle visibility

The Web Search checkbox (`#webSearchToggle`) sits in its own `#webSearchGroup` wrapper, which is hidden by default in the markup (`style="display:none"`) since it only makes sense for OpenRouter. `updateWebSearchVisibility(runtime)` shows/hides that wrapper by comparing `runtime === 'openrouter'`, and is called from two places: inside `openSettings()` (so it reflects whatever runtime is already saved when the modal opens) and inside the click handler on the runtime toggle buttons (`#runtimeOptions`), so switching from Ollama to OpenRouter *inside* the open modal reveals the toggle immediately, without needing to close and reopen Settings. The checked state itself is just a plain boolean read/written in `saveSettingsFromModal()`/`openSettings()` like any other toggle — there's no special validation preventing it from being `true` while the runtime is something other than OpenRouter, but `sendRequest()` only ever acts on it when `runtime === 'openrouter'` is also true, so a stale `true` value from a previous OpenRouter session is harmless if you switch runtimes without touching the toggle.
