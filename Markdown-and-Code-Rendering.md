# Markdown & Code Rendering

## Table of Contents
- [The rendering pipeline: `renderMarkdown()`](#the-rendering-pipeline-rendermarkdown)
- [Re-highlighting after streaming completes](#re-highlighting-after-streaming-completes)
- [Copy button mechanics](#copy-button-mechanics)
- [Vendor library loading](#vendor-library-loading)


Assistant messages are rendered as Markdown; user messages are not. This split is visible right in `appendMessageEl()`:

```js
const renderedContent = msg.role === 'assistant'
  ? renderMarkdown(msg.content)
  : `<p>${escapeHtml(msg.content).replace(/\n/g,'<br>')}</p>`;
```

User text is escaped and has newlines turned into `<br>` — deliberately *not* run through the Markdown parser, so a user typing `# hello` sees it literally, not as a heading. Only model output gets the full Markdown treatment.

## The rendering pipeline: `renderMarkdown()`

```js
function renderMarkdown(text) {
  if (typeof marked === 'undefined') return escapeHtml(text);   // graceful fallback if vendor lib failed to load
  marked.setOptions({
    highlight: (code, lang) => {
      if (hljs && lang && hljs.getLanguage(lang)) {
        try { return hljs.highlight(code, {language: lang}).value; } catch(e) {}
      }
      return hljs ? hljs.highlightAuto(code).value : escapeHtml(code);
    },
    breaks: true, gfm: true,
  });
  let html = marked.parse(text);
  html = html.replace(/<pre><code(?: class="language-([^"]+)")?>([\s\S]*?)<\/code><\/pre>/g, (_, lang, code) => {
    const l = lang || 'text';
    return `<div class="code-block-wrapper"><pre><div class="code-header">
      <span class="code-lang">${l}</span>
      <button class="copy-code-btn" onclick="copyCode(this)">...</button>
    </div><code>${code}</code></pre></div>`;
  });
  return html;
}
```

Three libraries/techniques compose here:

1. **`marked.js`** (vendored, `vendor/marked.min.js`) converts the raw Markdown string to HTML. `gfm: true` enables GitHub-Flavored Markdown (tables, strikethrough, fenced code blocks); `breaks: true` turns single newlines into `<br>` (so the model doesn't need blank lines between paragraphs for line breaks to show up).
2. **`highlight.js`** (vendored, `vendor/highlight.min.js`) is wired in as `marked`'s `highlight` callback — it's called once per code block *during* Markdown parsing, with the fenced code block's language tag (e.g. ` ```python `) and raw code. If the language is recognized, syntax-specific highlighting is applied; if not, `highlightAuto` guesses; if `hljs` itself failed to load, code falls back to plain escaped text.
3. **Post-processing regex** — after `marked.parse()` produces raw `<pre><code class="language-x">...</code></pre>` blocks, a regex rewrites every one of them to wrap it in a `.code-block-wrapper` with a header bar (language label + copy button). This step happens *after* Markdown parsing because `marked`/`highlight.js` have no concept of "add a UI chrome wrapper around code blocks" — that's pure Prefrontal-specific post-processing on the resulting HTML string.

### Why a regex instead of a custom `marked` renderer override?

`marked.js` supports renderer overrides (`marked.Renderer`) that could produce the wrapped HTML directly without a second regex pass. The current code uses post-hoc string replacement instead — simpler to write, but more fragile: the regex `<pre><code(?: class="language-([^"]+)")?>([\s\S]*?)<\/code><\/pre>` assumes `marked`'s exact default output shape for code blocks. If you upgrade `marked.min.js` to a version that changes its default code-block HTML structure even slightly, this regex can silently stop matching and code blocks will render without the copy-button chrome. Worth knowing if you bump the vendored library version.

## Re-highlighting after streaming completes

During streaming, `contentEl.innerHTML` is set via the `highlight` callback inside `marked.parse()` on every chunk — but once the full response is in, `sendRequest()` does one more pass:

```js
contentEl.querySelectorAll('pre code').forEach(el => {
  try { hljs.highlightElement(el); } catch(e) {}
});
```

This re-highlights every code block element directly via the DOM API rather than the string-based callback. This is a belt-and-suspenders step — it's there to fix any code blocks that may have been mid-stream (and thus syntactically incomplete, leading to imperfect highlighting) when they were first parsed, ensuring the final rendered code is freshly and fully highlighted once the language and full content are known.

## Copy button mechanics

`window.copyCode(btn)` walks up from the clicked button to the nearest `<pre>`, finds its `<code>` child, and copies `code.innerText` (not `innerHTML` — so highlighting `<span>` tags aren't included in the copied text) to the clipboard via `navigator.clipboard.writeText()`. It swaps the button's icon to a checkmark for 2 seconds as feedback, then reverts.

The same clipboard pattern is reused for `copyMsgContent()` (copies an entire message's raw `content` string — not the rendered HTML) and `copyDeviceId()`.

## Vendor library loading

Both `marked.min.js` and `highlight.min.js` are loaded as plain `<script>` tags in `index.html` (not via `import`/bundler), which is why `renderMarkdown()` defensively checks `typeof marked === 'undefined'` — if a fork removes or fails to load the vendor script, the app degrades to plain escaped text instead of throwing.
