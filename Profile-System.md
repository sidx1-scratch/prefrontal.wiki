# Profile System

## Table of Contents
- [Device ID generation](#device-id-generation)
- [First-run flow](#first-run-flow)
- [Avatar selection — a shared helper across two modals](#avatar-selection--a-shared-helper-across-two-modals)
- [A pre-existing bug worth knowing about](#a-pre-existing-bug-worth-knowing-about)
- [Export / import](#export--import)
- [Why a "device ID" at all if there's no server?](#why-a-device-id-at-all-if-theres-no-server)


The "profile" is a purely local, cosmetic identity — a display name, an emoji avatar, and a generated device ID. It is **not** an account system: there's no server it registers with, and its only purpose is to personalize the sidebar and to let you export/import that identity as a JSON file if you move between installs.

## Device ID generation

```js
function generateUUID() {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => {
    const r = Math.random() * 16 | 0;
    return (c === 'x' ? r : (r & 0x3 | 0x8)).toString(16);
  });
}
const shortId = id => id ? id.slice(0, 8).toUpperCase() : '—';
```

This is a textbook client-side UUID v4 generator using `Math.random()` (not `crypto.randomUUID()` — note this codebase predates or simply doesn't use the now-widely-supported native API, which would be a trivial one-line simplification if you're patching this). `shortId()` is purely for sidebar display — it shows the first 8 hex characters, uppercased, rather than the full 36-character UUID, to keep the sidebar compact.

## First-run flow

```js
function initProfile() {
  const exists = loadProfile();
  if (!exists || !state.profile?.deviceId) {
    const newId = generateUUID();
    state.profile = { deviceId: newId, displayName: '', avatar: '🧠', createdAt: new Date().toISOString() };
    showSetupModal();
  } else {
    renderProfileCard();
  }
}
```

If `localStorage` has no `prefrontal_profile` key (or it's malformed/missing a `deviceId`), a fresh profile object is created in memory and the **setup modal is forced open** — note `els.setupOverlay` has a click handler that calls `e.stopPropagation()` on the overlay itself, meaning clicking the dimmed background does **not** dismiss it like every other modal in the app does. The only way out is completing the form (entering a name) and clicking the complete button. This is a deliberate "you must set this up before using the app" gate, distinct from every other modal's standard dismiss-on-background-click behavior.

## Avatar selection — a shared helper across two modals

Both the first-run setup modal and the later "edit profile" modal use an emoji grid. Rather than duplicating click-wiring logic, one helper handles both:

```js
function bindAvatarGrid(grid, context) {
  grid.querySelectorAll('.avatar-btn').forEach(btn => {
    btn.onclick = () => {
      grid.querySelectorAll('.avatar-btn').forEach(b => b.classList.remove('selected'));
      btn.classList.add('selected');
      if (context === 'profile') updateProfilePreview();   // only the edit modal has a live preview
    };
  });
}
```

The `context` parameter (`'setup'` vs `'profile'`) is the only branch — it exists purely because the edit-profile modal has a live name/avatar preview pane that needs refreshing on every click, while the first-run setup modal doesn't bother with a preview at all.

## A pre-existing bug worth knowing about

`updateProfilePreview()` contains:

```js
const avatar = els.profileAvatarGrid?.querySelector('.avatar-btn.selected')?.data-emoji || state.profile?.avatar || '🧠';
```

`.data-emoji` is **not valid JavaScript property access** for a `dataset` attribute — it should be `.dataset.emoji`. As written, `?.data` evaluates to `undefined` on a DOM element (there's no `.data` property), so `undefined - emoji` is actually parsed as a *subtraction* (`undefined - emoji`), which is `NaN`, and `NaN || state.profile?.avatar` falls through to the right-hand side. In practice this means the **live avatar preview in the edit-profile modal silently always shows the previously-saved avatar**, never the newly clicked one, until you hit Save (since `saveProfileChanges()` correctly uses `.dataset.emoji`, the actual save is unaffected — only the live preview is stale). This is a real, present bug in the shipped code, useful to know if you're auditing or patching `app.js`.

## Export / import

```js
function exportProfile() {
  const data = { ...state.profile, appVersion: '1.0', exportedAt: new Date().toISOString() };
  download('prefrontal_profile.json', JSON.stringify(data, null, 2));
}
```

Reuses the same generic `download(filename, content)` helper used for chat exports (creates an `<a>` with a `Blob` URL and clicks it programmatically — no server round-trip, pure client-side file save).

Import is a `FileReader` read of the selected `.json` file, with one validation check (`if (!data.deviceId) throw new Error(...)`) before overwriting `state.profile` wholesale and persisting it. There's no merge logic — importing a profile fully replaces the current one, including its `deviceId`, so importing someone else's exported profile file would adopt their device ID too (harmless in practice since the ID isn't used for any security/authorization purpose, just display).

## Why a "device ID" at all if there's no server?

It exists purely as a stable, unique-looking identifier to display in the sidebar/profile card (`shortId(state.profile.deviceId)`) — a bit of local flavor ("this is *your* instance") rather than a functional requirement. Nothing in the networking code (`sendRequest`, `checkServer`) ever sends `deviceId` anywhere.
