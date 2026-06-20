# How to Upload / Edit Wiki Pages

Two ways to get pages onto this wiki. No git knowledge required for the first one.

## Option 1: GitHub web UI (no git, no terminal)

1. Go to the repo's **Wiki** tab: https://github.com/sidx1-scratch/prefrontal/wiki
2. Click **New Page** (or open an existing page and click **Edit**)
3. Set the page title to exactly match the filename used here (e.g. a page titled `Architecture Overview` should use spaces — GitHub auto-converts to `Architecture-Overview` as the URL slug, which is what every link in this wiki points to)
4. Open the matching `.md` file from the downloaded set, copy its full contents, paste into the GitHub editor
5. Click **Save Page**
6. Repeat for each file

This is the zero-setup path — works from any browser, no installs.

## Option 2: git (faster for uploading many pages at once)

GitHub wikis are themselves a git repository, separate from the main repo:

```bash
git clone https://github.com/sidx1-scratch/prefrontal.wiki.git
cd prefrontal.wiki
```

Drop all the downloaded `.md` files into this folder (filenames matter — `Architecture-Overview.md` becomes the page at `.../wiki/Architecture-Overview`), then:

```bash
git add .
git commit -m "Add code deep-dive documentation"
git push
```

You'll be prompted for your GitHub username and a **Personal Access Token** as the password (classic token with the `repo` scope: https://github.com/settings/tokens/new). Wiki repos don't support normal account passwords for push, and — as a rule — never paste a token into a chat or any non-private channel; only ever enter it directly into the `git push` credential prompt on your own machine.

## Page naming reference

For every link between pages to resolve correctly, filenames must match exactly (case-sensitive, hyphens not spaces):

```
Home.md
Architecture-Overview.md
State-and-Persistence.md
Message-Send-Pipeline.md
Backend-Adapters.md
Streaming-Internals.md
Markdown-and-Code-Rendering.md
Settings-Presets-and-Personas.md
Profile-System.md
Extending-Prefrontal.md
Build-PWA-and-Deployment.md
How-to-Upload-Wiki-Pages.md
```

`Home.md` is special — GitHub wikis automatically use it as the landing page.

## Updating a page later

Same as above: edit the file (web UI) or edit-commit-push (git), no extra registration step. The wiki has its own commit history, viewable via **Page History** on any wiki page.
